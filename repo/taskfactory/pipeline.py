"""End-to-end orchestration: ideate -> novelty + diversity filter -> generate/validate/repair -> package -> Harbor."""
import json, time
from pathlib import Path
from . import config, ideate, generate, verify, mutation, package, harbor_check
from .util import ensure_clone, new_worktree, drop_worktree, slugify, write_json


def build_one(repo: Path, wt_base: Path, c: ideate.Candidate, base_pass: list[str], do_mutation: bool = True):
    slug = slugify(c.id)
    log_dir = config.LOGS_DIR / slug
    gen, feedback, attempts = None, None, []
    for attempt in range(1, config.MAX_REPAIR_ROUNDS + 1):
        gen = generate.generate(wt_base, c, feedback, gen)
        wt = new_worktree(repo, slug)
        try:
            res = verify.validate(wt, gen, base_pass)
            mut = None
            if res["ok"] and do_mutation:
                mut = mutation.run_mutation(wt, res["test_files"])
                if mut["score"] is not None and mut["score"] < config.MIN_MUTATION_SCORE \
                        and attempt < config.MAX_REPAIR_ROUNDS:
                    survivors = [m["mutation"] for m in mut["mutants"] if not m["killed"]]
                    res = {"ok": False, "feedback": "tests are too weak; these deliberate bugs in your solution "
                           f"were NOT detected: {survivors}. Add tests that would catch them."}
            attempts.append({"attempt": attempt, "ok": res["ok"], "feedback": res.get("feedback", ""),
                             "mutation": mut and {k: mut[k] for k in ("total", "killed", "score")}})
            write_json(log_dir / f"attempt_{attempt}.json", {"attempt": attempts[-1], "generation": gen})
            if res["ok"]:
                task_dir = package.write_task(config.TASKS_DIR / slug, slug, c, gen, res, mut)
                if mut:
                    write_json(log_dir / "mutation.json", mut)
                return {"slug": slug, "title": c.title, "category": c.category, "attempts": len(attempts),
                        "f2p": len(res["f2p"]), "p2p": len(res["p2p"]),
                        "mutation_score": mut["score"] if mut else None, "task_dir": str(task_dir)}
            feedback = res["feedback"]
        finally:
            drop_worktree(repo, wt)
    return {"slug": slug, "title": c.title, "failed": True, "attempts": attempts}


def run_pipeline(n: int = config.N_TASKS, ideas_file: Path | None = None, skip_harbor: bool = False,
                 do_mutation: bool = True):
    t0 = time.time()
    repo = ensure_clone()
    wt_base = new_worktree(repo, "base")
    try:
        base_pass = verify.baseline_passing(wt_base)
        write_json(config.LOGS_DIR / "baseline.json",
                   {"commit": config.BASE_COMMIT, "tag": config.BASE_TAG, "passing_tests": len(base_pass)})
        if ideas_file and Path(ideas_file).exists():
            cands = [ideate.Candidate(**c) for c in json.loads(Path(ideas_file).read_text())["all"]]
        else:
            cands = ideate.propose(wt_base)
        kept = [c for c in cands if not ideate.exists_upstream(wt_base, c)]
        picked = ideate.select_diverse(kept, n)
        reserve = [c for c in kept if c not in picked]
        write_json(config.LOGS_DIR / "ideas.json", {
            "all": [c.model_dump() for c in cands],
            "rejected_exists_upstream": [c.id for c in cands if c not in kept],
            "selected": [c.id for c in picked]})
        done, queue = [], list(picked)
        while queue and len([d for d in done if not d.get("failed")]) < n:
            c = queue.pop(0)
            out = build_one(repo, wt_base, c, base_pass, do_mutation)
            done.append(out)
            if out.get("failed") and reserve:           # replace a failed task with the next-best candidate
                for r in reserve:
                    if all(ideate.jaccard(r, x) < 0.30 for x in picked if x is not c):
                        queue.append(r); reserve.remove(r); picked.append(r); break
        good = [d for d in done if not d.get("failed")]
        for d in good:
            d["harbor"] = {"skipped": "--skip-harbor"} if skip_harbor else \
                harbor_check.harbor_validate(Path(d["task_dir"]), config.LOGS_DIR / d["slug"])
        report = {"repo": config.REPO_NAME, "commit": config.BASE_COMMIT, "model": config.MODEL,
                  "baseline_passing": len(base_pass), "tasks": good,
                  "failed": [d for d in done if d.get("failed")], "seconds": round(time.time() - t0)}
        write_json(config.LOGS_DIR / "report.json", report)
        write_report_md(report)
        return report
    finally:
        drop_worktree(repo, wt_base)


def write_report_md(report: dict):
    L = [f"# Run report\n", f"- Repo: {report['repo']} @ `{report['commit']}`",
         f"- Model: {report['model']}", f"- Baseline passing tests: {report['baseline_passing']}",
         f"- Wall time: {report['seconds']} s\n",
         "| Task | Category | Attempts | Feature tests | Mutation score | nop | oracle |", "|---|---|---|---|---|---|---|"]
    for t in report["tasks"]:
        h = t.get("harbor", {})
        nop = h.get("nop", {}).get("reward", h.get("skipped", "n/a"))
        orc = h.get("oracle", {}).get("reward", h.get("skipped", "n/a"))
        L.append(f"| {t['slug']} | {t['category']} | {t['attempts']} | {t['f2p']} | {t['mutation_score']} | {nop} | {orc} |")
    if report["failed"]:
        L.append("\n## Candidates that failed after repair\n" + "\n".join(f"- {f['slug']}" for f in report["failed"]))
    (config.LOGS_DIR / "report.md").write_text("\n".join(L) + "\n")
