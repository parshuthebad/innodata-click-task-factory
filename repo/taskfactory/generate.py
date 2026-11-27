"""Stage 2: for one candidate, have the LLM write instruction + solution edits + tests (and repair them)."""
import ast
from pathlib import Path
from . import config, llm
from .ideate import Candidate, SYSTEM as IDEA_SYSTEM


def extract_symbols(wt: Path, symbols: list[str], budget: int = 60000) -> str:
    """Source of the named symbols (file::Class.method) so the model sees real code, not whole files."""
    out, used = [], 0
    for s in symbols:
        path, _, name = s.partition("::")
        f = wt / path
        if not f.exists():
            continue
        src = f.read_text()
        tree = ast.parse(src)
        node, scope = None, tree.body
        for part in filter(None, name.split(".")):
            node = next((n for n in scope if getattr(n, "name", None) == part), None)
            scope = getattr(node, "body", []) if node else []
        seg = ast.get_source_segment(src, node) if node else None
        if seg and used + len(seg) < budget:
            out.append(f"### {s}\n{seg}")
            used += len(seg)
    return "\n\n".join(out)


GEN_SYSTEM = IDEA_SYSTEM + """
You write the complete task package content. Output JSON:
{"instruction_md": "...", "edits":[{"path":"src/click/x.py","search":"exact existing text (must appear exactly once)","replace":"new text"}],
 "new_files":[{"path":"src/click/new.py","content":"..."}],
 "tests":[{"path":"tests/test_<feature>.py","content":"..."}]}
instruction_md is the ONLY thing the evaluated coding agent sees: state the goal, exact public names/signatures,
behaviours, error messages and edge cases the tests rely on, and what must keep working. Do not paste the solution.
Tests: pytest, 4-8 tests, each must FAIL before the solution and PASS after; test only behaviour that the
instruction specifies. Edits may only touch src/click/, docs/ or CHANGES.md; tests only tests/."""


def generate(wt: Path, c: Candidate, feedback: str | None = None, previous: dict | None = None) -> dict:
    user = f"Feature candidate:\n{c.model_dump_json(indent=2)}\n\nRelevant existing source:\n{extract_symbols(wt, c.symbols)}"
    if feedback and previous:
        user += ("\n\nYour previous attempt FAILED validation. Fix it and return the full corrected JSON.\n"
                 f"Previous attempt:\n{__import__("json").dumps(previous)[:30000]}\n\nValidation feedback:\n{feedback}")
    return llm.ask_json(GEN_SYSTEM, user, max_tokens=24000)
