# Coding Task Factory (Innodata AI Hackathon, Track 1)

An automated pipeline that reads `pallets/click` at a pinned release commit and **continuously produces realistic
feature-development task packages in Harbor 0.25.x format** - no hand-written tasks.

- Repo: https://github.com/pallets/click, tag `8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- Output: 5 substantively different tasks in `tasks/`, each a Harbor package
  (`instruction.md`, `solution/`, `tests/`, `environment/Dockerfile`, `task.toml`)
- Validation: every task is checked locally (pytest) and with Harbor (`nop` = 0.0, `oracle` = 1.0)

## Pipeline
```
clone @ base commit -> baseline suite (all pass) -> LLM ideation (12 candidates)
  -> novelty check (probe terms must not exist in src/docs) -> diversity filter (5 distinct)
  -> per task: LLM writes instruction + solution edits + tests
       -> validate on real repo: new tests FAIL before, PASS after, 0 regressions, not flaky
       -> mutation testing of the reference solution (tests must catch deliberate bugs)
       -> failures are fed back to the LLM (up to 3 repair rounds)
  -> package as Harbor task -> harbor run nop / oracle -> logs/report.md
```

## Requirements
Python 3.10+, Git, **Docker (running)**, `less` (click's pager tests need it: `sudo apt-get install -y less`),
an Anthropic API key (read from the environment, never committed).


## Run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # installs harbor==0.25.*
export ANTHROPIC_API_KEY=...               # optional: export TF_MODEL=<model id>
python -m taskfactory.cli run              # full pipeline, writes tasks/ and logs/
python -m taskfactory.cli validate         # re-run the Harbor nop/oracle matrix on tasks/
python -m taskfactory.cli dashboard        # Streamlit view of tasks, rewards, logs
python -m taskfactory.cli deck             # solution_deck.pdf with real numbers from logs/report.json
python -m pytest tests -q                  # smoke test (fake LLM) of validate -> mutate -> package
```
Useful flags: `--skip-harbor` (no Docker), `--no-mutation`, `--ideas-file logs/ideas.json` (reuse ideation).

## Reproduce one Harbor check by hand
```bash
harbor run -p tasks/<task> -a nop    -k 1 -o out --no-delete -y   # expect reward 0.0
harbor run -p tasks/<task> -a oracle -k 1 -o out --no-delete -y   # expect reward 1.0
```

## Layout
`taskfactory/` pipeline code - `tasks/` generated packages - `logs/` run report, ideas, per-attempt generations,
mutation results, Harbor logs - `docs/TECHNICAL.md` design notes - `docs/DEMO_SCRIPT.md` video script.
