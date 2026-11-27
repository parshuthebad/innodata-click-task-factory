"""Mutation testing of the generated tests: break the reference solution on purpose, tests must notice."""
import ast, re
from pathlib import Path
from . import config
from .util import run
from .verify import run_pytest

_CMP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE,
        ast.LtE: ast.Gt, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def changed_lines(wt: Path) -> dict[str, set[int]]:
    """Added line numbers per src file (staged diff vs base)."""
    _, d = run(["git", "diff", "--cached", "-U0", "--", "src"], cwd=wt)
    out, cur = {}, None
    for line in d.splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:]; out[cur] = set()
        m = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
        if m and cur:
            s, n = int(m.group(1)), int(m.group(2) or 1)
            out[cur].update(range(s, s + n))
    return out


class _Collect(ast.NodeVisitor):
    def __init__(self, lines):
        self.lines, self.sites = lines, []
    def _hit(self, node, kind):
        if getattr(node, "lineno", -1) in self.lines:
            self.sites.append((node, kind))
    def visit_Compare(self, n):
        if type(n.ops[0]) in _CMP: self._hit(n, "cmp")
        self.generic_visit(n)
    def visit_BoolOp(self, n): self._hit(n, "bool"); self.generic_visit(n)
    def visit_UnaryOp(self, n):
        if isinstance(n.op, ast.Not): self._hit(n, "not")
        self.generic_visit(n)
    def visit_Constant(self, n):
        if isinstance(n.value, bool) or (isinstance(n.value, int) and not isinstance(n.value, bool)):
            self._hit(n, "const")
    def visit_If(self, n): self._hit(n, "if"); self.generic_visit(n)


def _mutate(node, kind):
    if kind == "cmp":
        node.ops[0] = _CMP[type(node.ops[0])](); return "swap comparison"
    if kind == "bool":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And(); return "swap and/or"
    if kind == "not":
        return "drop not"
    if kind == "const":
        node.value = (not node.value) if isinstance(node.value, bool) else node.value + 1; return "change constant"
    if kind == "if":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test); return "negate if"


def run_mutation(wt: Path, test_files: list[str]) -> dict:
    results = []
    for rel, lines in changed_lines(wt).items():
        f = wt / rel
        original = f.read_text()
        probe = _Collect(lines); probe.visit(ast.parse(original))
        for i in range(len(probe.sites)):
            if len(results) >= config.MAX_MUTANTS:
                break
            tree = ast.parse(original)
            col = _Collect(lines); col.visit(tree)
            node, kind = col.sites[i]
            if kind == "not":
                desc = f"drop not @line {node.lineno}"
                # replace the Not node by its operand
                for parent in ast.walk(tree):
                    for fld, val in ast.iter_fields(parent):
                        if val is node: setattr(parent, fld, node.operand)
                        elif isinstance(val, list):
                            for j, x in enumerate(val):
                                if x is node: val[j] = node.operand
            else:
                desc = f"{_mutate(node, kind)} @line {node.lineno}"
            try:
                f.write_text(ast.unparse(ast.fix_missing_locations(tree)))
                r = run_pytest(wt, test_files)
                killed = any(v != "PASSED" for v in r.values()) or not r
            finally:
                f.write_text(original)
            results.append({"file": rel, "mutation": desc, "killed": killed})
    total = len(results)
    killed = sum(r["killed"] for r in results)
    return {"total": total, "killed": killed,
            "score": round(killed / total, 3) if total else None, "mutants": results}
