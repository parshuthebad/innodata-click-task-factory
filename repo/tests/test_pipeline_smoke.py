"""Smoke test of everything except the real LLM: a fake backend returns a tiny hand-written feature so we
can prove validate -> mutation -> package works against the real click repo. NOT used for submission tasks."""
import json, shutil
from pathlib import Path
from taskfactory import config, llm, pipeline, verify
from taskfactory.ideate import Candidate
from taskfactory.util import ensure_clone, new_worktree, drop_worktree

GEN = {
    "instruction_md": "# Add `click.utils.pluralize`\n\nAdd `pluralize(count, singular, plural=None)` to `click/utils.py`.\n"
                      "- Return `singular` when `count == 1`, otherwise `plural` (default `singular + 's'`).\n"
                      "- Raise `ValueError` if `count < 0`.\n",
    "edits": [{"path": "src/click/utils.py",
               "search": "def make_str(value: t.Any) -> str:",
               "replace": "def pluralize(count: int, singular: str, plural: str | None = None) -> str:\n"
                          "    \"\"\"Return ``singular`` for 1, else ``plural``.\"\"\"\n"
                          "    if count < 0:\n        raise ValueError(\"count must be >= 0\")\n"
                          "    if count == 1:\n        return singular\n"
                          "    return plural if plural is not None else singular + \"s\"\n\n\n"
                          "def make_str(value: t.Any) -> str:"}],
    "new_files": [],
    "tests": [{"path": "tests/test_pluralize.py", "content":
               "import pytest\nfrom click.utils import pluralize\n\n"
               "def test_one(): assert pluralize(1, 'file') == 'file'\n"
               "def test_many(): assert pluralize(3, 'file') == 'files'\n"
               "def test_zero(): assert pluralize(0, 'file') == 'files'\n"
               "def test_custom_plural(): assert pluralize(2, 'mouse', 'mice') == 'mice'\n"
               "def test_negative():\n    with pytest.raises(ValueError):\n        pluralize(-1, 'file')\n"}],
}


def test_validate_mutate_package(tmp_path, monkeypatch):
    llm.set_backend(lambda system, user: json.dumps(GEN))
    monkeypatch.setattr(config, "TASKS_DIR", tmp_path / "tasks")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    repo = ensure_clone()
    base = new_worktree(repo, "smoke-base")
    try:
        base_pass = verify.baseline_passing(base)
        c = Candidate(id="pluralize-helper", title="pluralize helper", category="testing-utils",
                      summary="x", files=["src/click/utils.py"])
        out = pipeline.build_one(repo, base, c, base_pass)
    finally:
        drop_worktree(repo, base)
        llm.set_backend(None)
    assert not out.get("failed"), out
    d = Path(out["task_dir"])
    for p in ["instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh", "solution/solution.patch",
              "tests/test.sh", "tests/grade.py", "tests/fail_to_pass.json", "tests/pass_to_pass.json"]:
        assert (d / p).exists(), p
    assert len(json.loads((d / "tests/fail_to_pass.json").read_text())) == 5
    assert config.BASE_COMMIT in (d / "task.toml").read_text()
    assert out["mutation_score"] is not None
