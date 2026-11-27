"""Stage 4: write a Harbor 0.25 task package (instruction.md, solution/, tests/, environment/, task.toml)."""
import json, shutil
from pathlib import Path
from . import config
from .ideate import Candidate

DOCKERFILE = f"""FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
# `less` is needed by click's pager tests; git is needed to clone the pinned commit and apply patches.
RUN apt-get update && apt-get install -y --no-install-recommends git less && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN git clone {config.REPO_URL} . && git checkout {config.BASE_COMMIT} && pip install -e . pytest
"""

SOLVE_SH = """#!/bin/bash
# Oracle: apply the reference implementation (a patch against the pinned commit).
set -e
cd /app
git apply "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/solution.patch"
"""

TEST_SH = """#!/bin/bash
# Copies the hidden feature tests into the repo, runs the whole suite, writes /logs/verifier/reward.txt
mkdir -p /logs/verifier
cd /app
cp -r /tests/feature_tests/. /app/tests/
python /tests/grade.py
"""

GRADE_PY = '''"""Reward: any regression fails -> 0.0 ; all feature tests pass -> 1.0 ; else share of passing feature tests."""
import json, re, subprocess, sys
from pathlib import Path

T = Path("/tests")
f2p = json.loads((T / "fail_to_pass.json").read_text())
p2p = json.loads((T / "pass_to_pass.json").read_text())
p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-rA", "--tb=no", "-p", "no:cacheprovider", "--continue-on-collection-errors", "tests"],
                   cwd="/app", capture_output=True, text=True)
out = p.stdout + p.stderr
Path("/logs/verifier/pytest.log").write_text(out)
res = {}
for line in out.splitlines():
    m = re.match(r"^(PASSED|FAILED|ERROR)\\s+(\\S.*?)(?:\\s+-\\s+.*)?$", line.strip())
    if m:
        res[m.group(2).strip()] = m.group(1)
if not res:
    sys.exit("pytest produced no results (environment crash)")        # no reward file => null reward
regressions = [t for t in p2p if res.get(t) != "PASSED"]
passed = [t for t in f2p if res.get(t) == "PASSED"]
reward = 0.0 if regressions else len(passed) / len(f2p)
Path("/logs/verifier/reward.txt").write_text(str(reward))
Path("/logs/verifier/details.json").write_text(json.dumps(
    {"reward": reward, "f2p_passed": len(passed), "f2p_total": len(f2p), "regressions": regressions[:20]}, indent=2))
print("reward", reward)
'''


def task_toml(slug: str, c: Candidate) -> str:
    desc = c.title.replace('"', "'")
    return f'''schema_version = "1.4"
artifacts = []

[task]
name = "innodata/click-{slug}"
version = "1.0.0"
description = "{desc}"
authors = []
keywords = ["click", "python", "feature-development", "{c.category}"]

[metadata]
repository = "{config.REPO_NAME}"
repository_url = "{config.REPO_URL.removesuffix('.git')}"
base_commit = "{config.BASE_COMMIT}"
base_tag = "{config.BASE_TAG}"
license = "{config.LICENSE}"
category = "{c.category}"
language = "python"
test_runner = "pytest"

[verifier]
timeout_sec = 900.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 1800.0

[environment]
network_mode = "public"
build_timeout_sec = 900.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
'''


def write_task(task_dir: Path, slug: str, c: Candidate, gen: dict, result: dict, mutation: dict | None) -> Path:
    if task_dir.exists():
        shutil.rmtree(task_dir)
    for d in ("environment", "solution", "tests/feature_tests"):
        (task_dir / d).mkdir(parents=True, exist_ok=True)
    (task_dir / "instruction.md").write_text(gen["instruction_md"].strip() + "\n")
    (task_dir / "task.toml").write_text(task_toml(slug, c))
    (task_dir / "environment" / "Dockerfile").write_text(DOCKERFILE)
    (task_dir / "solution" / "solution.patch").write_text(result["patch"])
    (task_dir / "solution" / "solve.sh").write_text(SOLVE_SH)
    t = task_dir / "tests"
    (t / "test.sh").write_text(TEST_SH)
    (t / "grade.py").write_text(GRADE_PY)
    (t / "fail_to_pass.json").write_text(json.dumps(result["f2p"], indent=2))
    (t / "pass_to_pass.json").write_text(json.dumps(result["p2p"], indent=2))
    for tf in gen["tests"]:
        dest = t / "feature_tests" / Path(tf["path"]).relative_to("tests")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(tf["content"])
    for p in (task_dir / "solution" / "solve.sh", t / "test.sh"):
        p.chmod(0o755)
    (task_dir / "meta.json").write_text(json.dumps(
        {"candidate": c.model_dump(), "mutation": mutation and {k: mutation[k] for k in ("total", "killed", "score")}}, indent=2))
    return task_dir
