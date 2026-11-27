import json, subprocess, sys
from pathlib import Path
import typer
from . import config, pipeline, harbor_check

app = typer.Typer(help="Coding Task Factory: generates Harbor feature-development tasks from pallets/click.")


@app.command()
def run(n: int = config.N_TASKS, ideas_file: Path = typer.Option(None, help="Reuse logs/ideas.json (skip ideation)"),
        skip_harbor: bool = typer.Option(False, help="Skip the Docker/Harbor nop+oracle check"),
        no_mutation: bool = typer.Option(False, help="Skip mutation testing")):
    """Full pipeline: ideate -> filter -> generate/validate/repair -> package -> Harbor check."""
    r = pipeline.run_pipeline(n, ideas_file, skip_harbor, not no_mutation)
    typer.echo(f"{len(r['tasks'])} tasks written to tasks/ ; report: logs/report.md")


@app.command()
def validate():
    """Run the Harbor validation matrix (nop=0.0, oracle=1.0) on everything in tasks/."""
    rp = config.LOGS_DIR / "report.json"
    report = json.loads(rp.read_text()) if rp.exists() else {"tasks": [], "failed": [], "repo": config.REPO_NAME,
            "commit": config.BASE_COMMIT, "model": config.MODEL, "baseline_passing": 0, "seconds": 0}
    by_slug = {t["slug"]: t for t in report["tasks"]}
    for d in sorted(p for p in config.TASKS_DIR.iterdir() if (p / "task.toml").exists()):
        h = harbor_check.harbor_validate(d, config.LOGS_DIR / d.name)
        by_slug.setdefault(d.name, {"slug": d.name, "category": "?", "attempts": "?", "f2p": "?",
                                    "mutation_score": None})["harbor"] = h
        typer.echo(f"{d.name}: {h}")
    report["tasks"] = list(by_slug.values())
    config.LOGS_DIR.mkdir(exist_ok=True)
    rp.write_text(json.dumps(report, indent=2))
    pipeline.write_report_md(report)


@app.command()
def dashboard():
    """Open the Streamlit dashboard."""
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(Path(__file__).with_name("dashboard.py"))])


@app.command()
def deck(out: Path = Path("solution_deck.pdf")):
    """Build the solution-deck PDF from logs/report.json (real numbers)."""
    from .deck import build_deck
    build_deck(out)
    typer.echo(f"wrote {out}")


if __name__ == "__main__":
    app()
