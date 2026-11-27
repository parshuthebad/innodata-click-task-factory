import json, os, re, shutil, subprocess
from pathlib import Path
from . import config


def run(cmd, cwd=None, env=None, timeout=900, check=False):
    """Run a command, return (returncode, combined output)."""
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
    out = (p.stdout or "") + (p.stderr or "")
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, cmd))} failed:\n{out[-2000:]}")
    return p.returncode, out


def ensure_clone(workdir: Path = config.WORK_DIR) -> Path:
    """Clone the target repo once and verify the pinned commit exists."""
    workdir.mkdir(parents=True, exist_ok=True)
    repo = workdir / "click"
    if not repo.exists():
        run(["git", "clone", "-q", config.REPO_URL, str(repo)], check=True, timeout=600)
    run(["git", "-C", str(repo), "cat-file", "-e", f"{config.BASE_COMMIT}^{{commit}}"], check=True)
    return repo


def new_worktree(repo: Path, name: str) -> Path:
    wt = repo.parent / f"wt-{name}"
    if wt.exists():
        run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)])
        shutil.rmtree(wt, ignore_errors=True)
    run(["git", "-C", str(repo), "worktree", "add", "--detach", "-f", str(wt), config.BASE_COMMIT],
        check=True)
    return wt


def drop_worktree(repo: Path, wt: Path):
    run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)])
    shutil.rmtree(wt, ignore_errors=True)


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False))
