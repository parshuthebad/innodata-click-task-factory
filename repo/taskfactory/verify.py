"""Stage 3: validate a generated candidate against the real repo, locally, before packaging."""
import re
from pathlib import Path
from . import config
from .util import run

OUTCOME = re.compile(r"^(PASSED|FAILED|ERROR)\s+(\S.*?)(?:\s+-\s+.*)?$")


def run_pytest(wt: Path, targets: list[str] | None = None) -> dict[str, str]:
    cmd = ["python3", "-m", "pytest", "-q", "-rA", "--tb=no", "-p", "no:cacheprovider", "-p", "no:randomly"]
    cmd += targets or ["tests"]
    _, out = run(cmd, cwd=wt, env={"PYTHONPATH": str(wt / "src"), "PYTHONDONTWRITEBYTECODE": "1"}, timeout=900)
    res = {}
    for line in out.splitlines():
        m = OUTCOME.match(line.strip())
        if m:
            res[m.group(2).strip()] = m.group(1)
    return res


def baseline_passing(wt: Path) -> list[str]:
    r = run_pytest(wt)
    ids = sorted(k for k, v in r.items() if v == "PASSED")
    if not ids:
        raise RuntimeError("Baseline suite produced no passing tests - is pytest/less installed?")
    bad = [k for k, v in r.items() if v != "PASSED"]
    if bad:
        raise RuntimeError(f"Base commit must pass its own suite; failing: {bad[:5]}")
    return ids


def _allowed(path: str, prefixes) -> bool:
    return not path.startswith("/") and ".." not in path and path.startswith(prefixes)


def apply_candidate(wt: Path, gen: dict) -> str | None:
    """Write tests + solution into a worktree. Returns an error string if the output is unusable."""
    for t in gen.get("tests", []):
        if not _allowed(t["path"], config.TEST_PREFIXES):
            return f"test path not allowed: {t['path']}"
    for p in gen.get("new_files", []) + gen.get("edits", []):
        if not _allowed(p["path"], config.SOLUTION_PREFIXES):
            return f"solution path not allowed: {p['path']}"
    if not gen.get("tests"):
        return "no tests produced"
    for t in gen["tests"]:
        f = wt / t["path"]; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t["content"])
    return None


def apply_solution(wt: Path, gen: dict) -> str | None:
    for e in gen.get("edits", []):
        f = wt / e["path"]
        if not f.exists():
            return f"edit target missing: {e['path']}"
        text = f.read_text()
        if text.count(e["search"]) != 1:
            return f"edit search text must match exactly once in {e['path']} (matched {text.count(e['search'])})"
        f.write_text(text.replace(e["search"], e["replace"]))
    for n in gen.get("new_files", []):
        f = wt / n["path"]; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(n["content"])
    return None


def solution_patch(wt: Path) -> str:
    run(["git", "add", "-A"], cwd=wt)
    _, diff = run(["git", "diff", "--cached", "--", ".", ":(exclude)tests"], cwd=wt)
    return diff


def validate(wt: Path, gen: dict, base_pass: list[str]) -> dict:
    """Returns {ok, feedback, f2p, p2p, patch}. wt must be a pristine base-commit worktree."""
    err = apply_candidate(wt, gen)
    if err:
        return {"ok": False, "feedback": err}
    test_files = [t["path"] for t in gen["tests"]]
    before = run_pytest(wt, test_files)
    if not before:
        return {"ok": False, "feedback": "new tests collected 0 tests (syntax/import error at base commit?)"}
    passing_early = [k for k, v in before.items() if v == "PASSED"]
    if passing_early:
        return {"ok": False, "feedback": f"these tests already pass WITHOUT the feature, make them fail first: {passing_early}"}
    err = apply_solution(wt, gen)
    if err:
        return {"ok": False, "feedback": err}
    after = run_pytest(wt)
    # Feature tests = every test id that lives in the new test files (before the feature, an import error
    # shows up as ONE file-level ERROR id, so ids must be taken from the post-solution run).
    f2p = sorted(k for k in after if k.split("::")[0] in test_files and "::" in k)
    not_fixed = [k for k in after if k.split("::")[0] in test_files and after[k] != "PASSED"]
    if len(f2p) < 3:
        return {"ok": False, "feedback": f"need at least 3 feature tests, found {len(f2p)}"}
    if not_fixed:
        return {"ok": False, "feedback": f"feature tests still failing with your solution: {not_fixed}. Fix solution or tests."}
    regressions = [t for t in base_pass if after.get(t) != "PASSED"]
    if regressions:
        return {"ok": False, "feedback": f"existing tests broke (regressions): {regressions[:15]}"}
    again = run_pytest(wt, test_files)           # flakiness check
    if any(v != "PASSED" for v in again.values()):
        return {"ok": False, "feedback": "feature tests are flaky (second run differed)"}
    patch = solution_patch(wt)
    if not patch.strip():
        return {"ok": False, "feedback": "solution produced an empty patch"}
    return {"ok": True, "feedback": "", "f2p": f2p, "p2p": base_pass, "patch": patch, "test_files": test_files}
