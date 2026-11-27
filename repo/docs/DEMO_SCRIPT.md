# Demo video script (about 5 minutes)

Record the screen and terminal. Upload as Unlisted on YouTube (or Drive with "anyone with the link").

| Time | Show | Say |
|---|---|---|
| 0:00 | README title + repo/commit | "Coding Task Factory: turns a pinned commit of pallets/click into Harbor feature-development tasks automatically." |
| 0:30 | Architecture diagram (deck slide 3) | "LLM proposes; the real repo and Harbor decide what is valid." |
| 1:00 | Terminal: `python -m taskfactory.cli run` | "One command. It clones click at 8.5.1, confirms the baseline suite passes, asks the model for 12 ideas, drops any that already exist, and picks 5 diverse ones." |
| 2:00 | Live log of one task: validate, mutation score, repair round | "Tests must fail before and pass after; deliberate bugs in the solution must be caught; failures go back to the model." |
| 3:00 | `tasks/<one>/` tree, open `instruction.md`, `solution.patch`, `tests/`, `task.toml` | "Standard Harbor package. base_commit is the full 40-character hash." |
| 3:45 | `harbor run ... -a nop` then `-a oracle` | "nop scores 0.0, oracle scores 1.0." |
| 4:30 | `logs/report.md` + dashboard | "Five different tasks, validation evidence, mutation scores." |
| 4:50 | Close | "Repeatable in Docker from a clean clone with the commands in the README." |

Tip: if the full run is slow, record with `--ideas-file logs/ideas.json` for a faster replay of generation and validation.
