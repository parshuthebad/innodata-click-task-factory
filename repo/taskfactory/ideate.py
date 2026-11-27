"""Stage 1: propose candidate features, reject ones that already exist, pick a diverse set."""
import ast, re
from pathlib import Path
from pydantic import BaseModel, Field
from . import config, llm

CATEGORIES = ["parameter-types", "option-behaviour", "help-formatting", "context-and-config",
              "shell-completion", "testing-utils", "termui", "error-handling", "command-structure"]


class Candidate(BaseModel):
    id: str
    title: str
    category: str
    summary: str
    behaviours: list[str] = Field(default_factory=list)   # testable statements
    files: list[str] = Field(default_factory=list)        # e.g. src/click/types.py
    symbols: list[str] = Field(default_factory=list)      # e.g. src/click/types.py::IntRange
    probe_terms: list[str] = Field(default_factory=list)  # new public names it would add


def repo_map(wt: Path) -> str:
    """Compact map of the package: modules + public classes/functions with 1-line docstrings."""
    lines = []
    for f in sorted((wt / "src" / "click").glob("*.py")):
        tree = ast.parse(f.read_text())
        lines.append(f"## {f.relative_to(wt)} ({len(f.read_text().splitlines())} lines)")
        for n in tree.body:
            if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and not n.name.startswith("_"):
                doc = (ast.get_docstring(n) or "").splitlines()[:1]
                lines.append(f"- {n.name}: {doc[0] if doc else ''}")
    return "\n".join(lines)[:30000]


SYSTEM = """You design feature-development tasks for evaluating AI coding agents on the Python library pallets/click.
Rules: every task is a NEW feature or a deliberate change to existing behaviour (never a bug fix); it must be
backwards compatible so ALL existing tests keep passing; deterministic and testable with pytest and click's
CliRunner (no network, no real terminal, no external credentials); small enough for one focused change
(roughly 20-120 changed lines). Tasks must differ in behaviour, rules or interactions - not wording."""


def propose(wt: Path, n: int = config.N_CANDIDATES) -> list[Candidate]:
    user = f"""Repository map at the base commit:\n{repo_map(wt)}\n
Propose {n} candidate features. Use categories from {CATEGORIES} and spread them out.
JSON: {{"candidates":[{{"id":"kebab-id","title":"...","category":"...","summary":"2-3 sentences",
"behaviours":["precise testable statement", "..."],"files":["src/click/xxx.py"],
"symbols":["src/click/xxx.py::ClassOrFunc"],"probe_terms":["new_public_name"]}}]}}"""
    data = llm.ask_json(SYSTEM, user)
    return [Candidate(**c) for c in data["candidates"]]


def exists_upstream(wt: Path, c: Candidate) -> bool:
    """Novelty check: a probe term (a name the feature would introduce) already in src/docs => reject."""
    hay = "\n".join(p.read_text(errors="ignore") for p in
                    list((wt / "src").rglob("*.py")) + list((wt / "docs").rglob("*.md")))
    return any(re.search(rf"\b{re.escape(t)}\b", hay) for t in c.probe_terms if t)


def _tokens(c: Candidate) -> set[str]:
    text = " ".join([c.title, c.summary, *c.behaviours, *c.files])
    return {w for w in re.findall(r"[a-z_]{4,}", text.lower())}


def jaccard(a: Candidate, b: Candidate) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / max(1, len(ta | tb))


def select_diverse(cands: list[Candidate], k: int = config.N_TASKS, max_sim: float = 0.30) -> list[Candidate]:
    """Greedy: first one per category, then relax; always enforce pairwise text similarity < max_sim."""
    chosen: list[Candidate] = []
    for relax_category in (False, True):
        for c in cands:
            if len(chosen) == k or c in chosen:
                continue
            if not relax_category and any(c.category == x.category for x in chosen):
                continue
            if all(jaccard(c, x) < max_sim for x in chosen):
                chosen.append(c)
    return chosen
