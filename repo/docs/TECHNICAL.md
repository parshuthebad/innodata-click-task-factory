# Technical explanation

## Design decisions
- **Target:** pallets/click (Python, pytest). Pipeline is Python; every task runs with click's own language,
  dependencies and test runner inside Docker (`python:3.12-slim`, `pip install -e . pytest`).
- **Base commit:** release tag 8.5.1, full hash `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, recorded in every
  `task.toml` under `[metadata] base_commit`. At this commit the suite passes (2434 passed, 24 skipped,
  1 xfailed locally with `less` installed).
- **Pipeline over handcrafting:** the LLM only proposes and drafts; **the repo is the judge.** Nothing is packaged
  unless it passes real validation, so output quality does not depend on manual correction.

## Stages
1. **Ideation** (`ideate.py`): the model sees a compact map of the public API and proposes 12 candidate features
   (category, summary, testable behaviours, files/symbols, probe terms). Rules: new feature or changed behaviour,
   no bug fixes, backwards compatible, deterministic, no network or credentials.
2. **Novelty check:** each candidate lists the new public names it would introduce; if any already appears in
   `src/` or `docs/` at the base commit the candidate is dropped (feature must not exist upstream).
3. **Diversity filter:** greedy selection - one per category first, then relaxed - with pairwise Jaccard text
   similarity below 0.30. Tasks must differ in behaviour, rules or interactions, not wording.
4. **Generation** (`generate.py`): for one candidate the model receives the real source of the named symbols and
   returns `instruction_md`, search/replace `edits`, `new_files` and `tests`. Paths are allow-listed
   (`src/click/`, `docs/`, `CHANGES.md` for solutions; `tests/` for tests).
5. **Validation** (`verify.py`): in a fresh git worktree at the base commit: (a) new tests must all fail without
   the solution (so `nop` scores exactly 0.0); (b) with the solution all new tests pass (>= 3 tests);
   (c) every test that passed at baseline still passes (no regressions); (d) new tests pass again on re-run
   (flakiness check); (e) the solution is exported as `git diff` excluding `tests/`.
6. **Mutation testing** (`mutation.py`): an AST mutator changes only the lines the solution added (comparison
   swaps, and/or swaps, negated conditions, changed constants, dropped `not`). A mutant is *killed* if any feature
   test fails. Score below 0.5 sends the surviving mutants back to the model as repair feedback.
7. **Repair loop** (`pipeline.py`): up to 3 rounds; a candidate that still fails is replaced by the next-best
   reserve candidate, so the run still ends with 5 tasks when possible.
8. **Packaging** (`package.py`) and **Harbor matrix** (`harbor_check.py`): `nop` expected 0.0, `oracle` 1.0.

## Reward logic (`tests/grade.py` inside each task)
Any regression -> 0.0; all feature tests pass -> 1.0; otherwise the share of passing feature tests.
No parseable pytest output -> no reward file (null reward = environment crash).

## Models and tools declared
- LLM: Anthropic Claude via the API (default model id `claude-sonnet-5-5`, override with `TF_MODEL`) for ideation,
  generation and repair. Every call is logged to `logs/llm_calls.jsonl`.
- Libraries: Python, Typer, Pydantic, Streamlit, reportlab, pytest, Harbor 0.25.x, Docker, Git.
- Reused components: Harbor task format and CLI; click's own test suite as the regression oracle.
- No security-exploit tasks, no network access or credentials needed by any task's tests.

## Known limits / honest notes
- The mutation tester is a small custom AST mutator, not a full tool; equivalent mutants can lower the score.
- Feature tests are written by a model, so `instruction.md` clarity is checked indirectly (tests must be passable
  by the reference solution) - review the five instructions before submitting.
- `task.toml` uses `environment_mode = "shared"` so `tests/test.sh` runs in the agent's container.
