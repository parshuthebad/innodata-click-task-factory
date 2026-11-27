"""Stage 5: official validation matrix with Harbor: nop must score 0.0, oracle must score 1.0."""
import json, shutil
from pathlib import Path
from . import config
from .util import run


def _reward(out_dir: Path) -> float | None:
    for f in sorted(out_dir.rglob("reward.txt")):
        try:
            return float(f.read_text().strip())
        except ValueError:
            pass
    for f in sorted(out_dir.rglob("rewards.json")):
        try:
            return float(next(iter(json.loads(f.read_text()).values())))
        except Exception:
            pass
    return None          # null reward = environment crash


def harbor_validate(task_dir: Path, log_dir: Path) -> dict:
    if not shutil.which("harbor"):
        return {"skipped": "harbor CLI not on PATH"}
    if not shutil.which("docker"):
        return {"skipped": "docker not available"}
    res = {}
    for agent, expected in (("nop", 0.0), ("oracle", 1.0)):
        out = config.WORK_DIR / "harbor-out" / task_dir.name / agent
        shutil.rmtree(out, ignore_errors=True)
        rc, text = run(["harbor", "run", "-p", str(task_dir), "-a", agent, "-k", "1",
                        "-o", str(out), "--no-delete", "-y"], timeout=3600)
        (log_dir / f"harbor_{agent}.log").parent.mkdir(parents=True, exist_ok=True)
        (log_dir / f"harbor_{agent}.log").write_text(text)
        r = _reward(out)
        res[agent] = {"reward": r, "expected": expected, "pass": r == expected}
    res["pass"] = res["nop"]["pass"] and res["oracle"]["pass"]
    return res
