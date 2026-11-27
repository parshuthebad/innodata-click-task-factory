"""Central configuration. Everything that pins the run to one repo/commit lives here."""
import os
from pathlib import Path

REPO_URL = "https://github.com/pallets/click.git"
REPO_NAME = "pallets/click"
BASE_TAG = "8.5.1"
# Full 40-char hash of release tag 8.5.1 (recorded in every task.toml as base_commit)
BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
LICENSE = "BSD-3-Clause"

MODEL = os.environ.get("TF_MODEL", "claude-sonnet-5-5")   # declared in docs/TECHNICAL.md
N_TASKS = 5
N_CANDIDATES = 12
MAX_REPAIR_ROUNDS = 3
MIN_MUTATION_SCORE = 0.5
MAX_MUTANTS = 20

ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = ROOT / "tasks"
LOGS_DIR = ROOT / "logs"
WORK_DIR = ROOT / ".work"

# Where a solution / tests may touch. Anything else is rejected (keeps tasks clean and safe).
SOLUTION_PREFIXES = ("src/click/", "docs/", "CHANGES.md")
TEST_PREFIXES = ("tests/",)
