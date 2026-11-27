import json
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
st.set_page_config(page_title="Coding Task Factory", layout="wide")
st.title("Coding Task Factory - pallets/click")
rp = ROOT / "logs" / "report.json"
if not rp.exists():
    st.info("No run yet. Run `python -m taskfactory.cli run` first."); st.stop()
rep = json.loads(rp.read_text())
c1, c2, c3 = st.columns(3)
c1.metric("Tasks generated", len(rep["tasks"])); c2.metric("Baseline tests passing", rep["baseline_passing"])
c3.metric("Run time (s)", rep["seconds"])
st.caption(f"Base commit {rep['commit']} | model {rep['model']}")
rows = []
for t in rep["tasks"]:
    h = t.get("harbor", {})
    rows.append({"task": t["slug"], "category": t["category"], "attempts": t["attempts"],
                 "feature tests": t["f2p"], "mutation score": t["mutation_score"],
                 "nop reward": h.get("nop", {}).get("reward", h.get("skipped")),
                 "oracle reward": h.get("oracle", {}).get("reward", h.get("skipped"))})
st.dataframe(rows, use_container_width=True)
pick = st.selectbox("Inspect task", [t["slug"] for t in rep["tasks"]])
d = ROOT / "tasks" / pick
tab1, tab2, tab3 = st.tabs(["instruction.md", "solution.patch", "feature tests"])
tab1.markdown((d / "instruction.md").read_text())
tab2.code((d / "solution" / "solution.patch").read_text(), language="diff")
for f in (d / "tests" / "feature_tests").rglob("*.py"):
    tab3.code(f.read_text(), language="python")
