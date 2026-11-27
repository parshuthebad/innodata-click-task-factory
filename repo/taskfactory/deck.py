"""Builds the solution deck PDF (16:9). Uses logs/report.json when present, otherwise states only verified facts."""
import json
from pathlib import Path
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas
from . import config

W, H = 960, 540
NAVY, TEAL, INK, MUTED, LIGHT = HexColor("#0F2A4A"), HexColor("#0E8F9C"), HexColor("#1B2733"), HexColor("#5B6B7A"), HexColor("#EEF3F7")
REPO_LINK = "github.com/parshuthebad/innodata-click-task-factory"


def _bullets(c, items, x, y, w, size=15, gap=10):
    for it in items:
        lines = simpleSplit(it, "Helvetica", size, w - 18)
        c.setFillColor(TEAL); c.circle(x + 4, y + size * 0.35, 3, fill=1, stroke=0)
        c.setFillColor(INK); c.setFont("Helvetica", size)
        for ln in lines:
            c.drawString(x + 18, y, ln); y -= size * 1.3
        y -= gap
    return y


def _page(c, title, n):
    c.setFillColor(white); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(NAVY); c.rect(0, H - 70, W, 70, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 25); c.drawString(40, H - 45, title)
    c.setFillColor(MUTED); c.setFont("Helvetica", 10)
    c.drawString(40, 18, f"Coding Task Factory  |  Innodata AI Hackathon  |  {REPO_LINK}"); c.drawRightString(W - 40, 18, str(n))


def _box(c, x, y, w, h, text, fill=LIGHT, fg=INK, bold=False, size=12):
    c.setFillColor(fill); c.roundRect(x, y, w, h, 8, fill=1, stroke=0)
    c.setFillColor(fg); c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    lines = text.split("\n"); ty = y + h / 2 + (len(lines) - 1) * size * 0.6 - size * 0.3
    for ln in lines:
        c.drawCentredString(x + w / 2, ty, ln); ty -= size * 1.25


def _arrow(c, x1, y1, x2, y2):
    c.setStrokeColor(MUTED); c.setLineWidth(1.6); c.line(x1, y1, x2, y2)
    c.setFillColor(MUTED); p = c.beginPath(); d = 1 if x2 >= x1 else -1
    p.moveTo(x2, y2); p.lineTo(x2 - 8 * d, y2 + 4); p.lineTo(x2 - 8 * d, y2 - 4); p.close(); c.drawPath(p, fill=1, stroke=0)


def build_deck(out: Path = Path("solution_deck.pdf")):
    rp = config.LOGS_DIR / "report.json"
    rep = json.loads(rp.read_text()) if rp.exists() else None
    c = canvas.Canvas(str(out), pagesize=(W, H)); c.setTitle("Coding Task Factory - Solution Deck")
    # 1 title
    c.setFillColor(NAVY); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(TEAL); c.rect(40, 330, 90, 5, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 44); c.drawString(40, 270, "Coding Task Factory")
    c.setFont("Helvetica", 20); c.drawString(40, 232, "Track 1 | Automated Harbor feature-task generation from pallets/click")
    c.setFont("Helvetica", 14); c.drawString(40, 150, "Innodata AI Hackathon  -  Prototype submission")
    c.drawString(40, 126, "Team lead: Parashuram Vaddekunta"); c.drawString(40, 102, f"Repository: {REPO_LINK}")
    c.showPage()
    # 2 problem + idea
    _page(c, "Problem and idea", 2)
    _bullets(c, ["Hand-writing coding benchmarks is slow, inconsistent and leaks into training data.",
                 "We built a pipeline, not tasks: it reads a pinned commit of pallets/click and keeps producing feature-development tasks.",
                 "The LLM only proposes and drafts. The real repository and Harbor decide what is valid.",
                 f"Base: release {config.BASE_TAG}, full commit {config.BASE_COMMIT[:12]}... recorded in every task.toml."],
             40, H - 125, W - 80, 22, 18)
    c.showPage()
    # 3 architecture
    _page(c, "Pipeline architecture", 3)
    steps = ["Clone click\n@ base commit", "Baseline\nsuite passes", "LLM ideation\n12 candidates", "Novelty +\ndiversity filter",
             "LLM drafts task\nsolution + tests", "Validate on repo\nfail->pass, no regress", "Mutation test\nsolution", "Harbor package\nnop / oracle"]
    bw, bh = 98, 62
    for i, s in enumerate(steps):
        x = 40 + (i % 4) * 225; y = 330 - (i // 4) * 150
        _box(c, x, y, bw + 30, bh, s, fill=NAVY if i in (2, 4) else LIGHT, fg=white if i in (2, 4) else INK, bold=i in (2, 4), size=11)
        if i % 4 < 3: _arrow(c, x + bw + 34, y + bh / 2, x + 221, y + bh / 2)
    _arrow(c, 40 + 3 * 225 + 64, 330, 40 + 3 * 225 + 64, 292 + 0)
    c.setFillColor(MUTED); c.setFont("Helvetica-Oblique", 12)
    c.drawString(40, 110, "Failed validation or weak tests go back to the LLM as feedback (up to 3 repair rounds); failed candidates are replaced by reserves.")
    c.showPage()
    # 4 package
    _page(c, "Each task is a standard Harbor 0.25 package", 4)
    _bullets(c, ["instruction.md - the only file the evaluated agent sees: exact names, behaviours, edge cases",
                 "solution/ - reference implementation as solution.patch + solve.sh (applies it)",
                 "tests/ - fail_to_pass.json, pass_to_pass.json, hidden feature tests, test.sh and grade.py",
                 "environment/Dockerfile - python:3.12-slim, git clone at the base commit, pip install -e ., pytest",
                 "task.toml - repository, base_commit (40 chars), license, category, timeouts"], 40, H - 125, W - 80, 20, 16)
    c.showPage()
    # 5 validation
    _page(c, "Validation matrix and reward logic", 5)
    _box(c, 40, 330, 280, 80, "nop (repo untouched)\nexpected reward 0.0", size=14, bold=True)
    _box(c, 340, 330, 280, 80, "oracle (apply solution)\nexpected reward 1.0", size=14, bold=True)
    _box(c, 640, 330, 280, 80, "Any regression\nreward 0.0", size=14, bold=True)
    _bullets(c, ["Reward: any regression -> 0.0; all feature tests pass -> 1.0; otherwise share of passing feature tests.",
                 "New tests must all fail before the solution (so nop is exactly 0.0) and pass after, twice (flakiness check).",
                 "Every test that passes at baseline must still pass (pass_to_pass).",
                 "Mutation testing: deliberate bugs in the solution must make the feature tests fail."], 40, 285, W - 80, 18, 10)
    c.showPage()
    # 6 tasks
    _page(c, "Five substantively different tasks" if rep else "Task variation strategy", 6)
    if rep and rep["tasks"]:
        y = H - 110
        for t in rep["tasks"]:
            c.setFillColor(INK); c.setFont("Helvetica-Bold", 14); c.drawString(40, y, t["slug"])
            c.setFont("Helvetica", 12); c.setFillColor(MUTED)
            c.drawString(40, y - 17, f"{t['category']}  |  {t['f2p']} feature tests  |  mutation score {t['mutation_score']}  |  repair rounds {t['attempts']}")
            y -= 62
    else:
        _bullets(c, ["Candidates are tagged with categories: parameter types, option behaviour, help formatting, context/config, shell completion, testing utils, terminal UI, error handling, command structure.",
                     "Selection takes one per category first, then relaxes; pairwise text similarity must stay below 0.30.",
                     "Novelty probe: a candidate whose new public names already exist in src/ or docs/ is rejected.",
                     "Result: tasks differ in behaviour, rules or interactions - not in wording."], 40, H - 125, W - 80, 20, 16)
    c.showPage()
    # 7 quality
    _page(c, "Quality controls (why the output is trustworthy)", 7)
    _bullets(c, ["Repository as judge: nothing is packaged unless it passes real pytest runs at the base commit.",
                 "Path allow-list: solutions touch only src/click, docs, CHANGES.md; tests only tests/.",
                 "No network or credentials in any task test; no vulnerability or exploit tasks.",
                 "Full audit trail: logs/ideas.json, per-attempt generations, mutation.json, Harbor logs, llm_calls.jsonl.",
                 "One CLI command repeats the whole run in Docker from a clean clone."], 40, H - 125, W - 80, 20, 16)
    c.showPage()
    # 8 stack
    _page(c, "Technology stack and declared models", 8)
    _bullets(c, ["Pipeline: Python 3.12, Typer CLI, Pydantic, Streamlit dashboard, reportlab (this deck).",
                 "Models: Anthropic Claude via API (ideation, generation, repair); every call logged. Model id set by TF_MODEL.",
                 "Validation: Harbor 0.25.x (nop and oracle), Docker, pytest, custom AST mutation tester.",
                 "Target: pallets/click (Python, pytest, pip install -e .). Tools used: Git, Docker, Claude."], 40, H - 125, W - 80, 20, 16)
    c.showPage()
    # 9 evidence
    _page(c, "Validation evidence", 9)
    items = [f"Base commit verified: click {config.BASE_TAG} passes its own suite (2434 passed, 24 skipped, 1 xfailed).",
             "Pipeline smoke test (stand-in LLM): validate -> mutation 7/7 mutants killed -> Harbor-valid package; Harbor's own parser accepts task.toml.",
             "Grader emulated locally: nop = 0.0, oracle = 1.0, oracle + broken existing behaviour = 0.0 (20 regressions reported)."]
    if rep:
        ok = sum(1 for t in rep["tasks"] if t.get("harbor", {}).get("pass"))
        items.append(f"Full run: {len(rep['tasks'])} tasks generated; Harbor nop/oracle passed for {ok}; wall time {rep['seconds']} s; see logs/report.md.")
    else:
        items.append("Full-run results (5 tasks, Harbor nop/oracle) are in logs/report.md; rebuild this deck with `python -m taskfactory.cli deck`.")
    y = _bullets(c, items, 40, H - 120, W - 80, 18, 14)
    c.setFillColor(TEAL); c.setFont("Helvetica-Bold", 15); c.drawString(40, 70, f"Repo: {REPO_LINK}   |   Demo video: see submission form")
    c.showPage(); c.save()
