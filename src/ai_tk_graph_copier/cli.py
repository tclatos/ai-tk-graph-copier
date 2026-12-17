"""`genai-new` — create, update and check genai-tk / genai-graph projects.

Thin wrapper around Copier: it adds presets, smart defaults (git identity, sibling checkouts),
environment pre-flight checks and a `doctor` command. Plain `copier copy|update --trust` works too.
"""

import os
import subprocess
import sys
from pathlib import Path
from typing import Annotated

import typer
import yaml
from copier.errors import CopierError
from rich.console import Console
from rich.table import Table

from ai_tk_graph_copier import DEFAULT_TEMPLATE
from ai_tk_graph_copier.preflight import Check, environment_checks, find_siblings, needs_docker, sibling_checks

app = typer.Typer(no_args_is_help=True, help=__doc__.splitlines()[0])
console = Console()

ANSWERS_FILE = ".copier-answers.yml"

PRESETS: dict[str, dict[str, object]] = {
    "agent": {"project_type": "agent", "with_graph": False},
    "workflow": {"project_type": "workflow", "with_graph": False},
    "graph": {"project_type": "both", "with_graph": True},
    "custom": {},
}
PRESET_HELP = {
    "agent": "Agent app — agent profiles, tools, skills",
    "workflow": "Workflow app — Prefect flows with YAML profiles",
    "graph": "GraphRAG app — agents + workflows + genai-graph",
    "custom": "Answer every question yourself",
}

DataOption = Annotated[
    list[str] | None,
    typer.Option("--data", "-d", help="Answer a question: KEY=VALUE (VALUE parsed as YAML, e.g. 'extras=[streamlit]')"),
]


def parse_data(items: list[str] | None) -> dict[str, object]:
    """Parse ``KEY=VALUE`` pairs; values are YAML so lists and booleans work."""
    data: dict[str, object] = {}
    for item in items or []:
        key, sep, value = item.partition("=")
        if not sep:
            raise typer.BadParameter(f"expected KEY=VALUE, got '{item}'")
        data[key.strip()] = yaml.safe_load(value)
    return data


def _git_identity() -> dict[str, str]:
    identity = {}
    for key, answer in (("user.name", "author_name"), ("user.email", "author_email")):
        proc = subprocess.run(["git", "config", "--get", key], capture_output=True, text=True, check=False)
        if proc.returncode == 0 and proc.stdout.strip():
            identity[answer] = proc.stdout.strip()
    return identity


def smart_defaults(dest: Path) -> dict[str, object]:
    """Defaults inferred from the environment: project name, git identity and nearby genai-tk checkouts."""
    name = dest.resolve().name.replace("-", " ").replace("_", " ").strip()
    defaults: dict[str, object] = {"project_name": name.title() if name.islower() else name, **_git_identity()}
    siblings = find_siblings(dest.resolve().parent)
    if siblings is not None:
        defaults["dep_source"] = "local"
        defaults["siblings_dir"] = os.path.relpath(siblings, dest.resolve())
    return defaults


def _print_checks(title: str, checks: list[Check]) -> bool:
    table = Table(title=title, show_header=True)
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Detail", overflow="fold")
    style = {"pass": "[green]✓ pass[/green]", "warn": "[yellow]⚠ warn[/yellow]", "fail": "[red]✗ FAIL[/red]"}
    for check in checks:
        table.add_row(check.name, style[check.status], check.detail)
    console.print(table)
    return all(c.status != "fail" for c in checks)


def _choose_preset() -> str:
    import questionary

    choice = questionary.select(
        "Project preset:",
        choices=[questionary.Choice(f"{k:<9} {v}", value=k) for k, v in PRESET_HELP.items()],
    ).ask()
    if choice is None:
        raise typer.Abort()
    return choice


@app.command()
def new(
    dest: Annotated[Path, typer.Argument(help="Directory of the new project")],
    preset: Annotated[str | None, typer.Option("--preset", "-p", help=f"One of: {', '.join(PRESETS)}")] = None,
    data: DataOption = None,
    template: Annotated[str, typer.Option("--template", "-t", help="Template source (git URL or path)")] = (
        DEFAULT_TEMPLATE
    ),
    ref: Annotated[str | None, typer.Option("--ref", help="Template git ref (tag/branch); default: latest tag")] = None,
    defaults: Annotated[bool, typer.Option("--defaults", help="Accept defaults for unanswered questions")] = False,
    skip_setup: Annotated[bool, typer.Option("--skip-setup", help="Do not run uv sync / skills sync / doctor")] = False,
) -> None:
    """Create a new project (interactive questionnaire, pre-filled by the preset)."""
    from copier import run_copy

    answers = parse_data(data)
    if skip_setup:
        answers["run_setup"] = False

    if preset is None:
        preset = "custom" if (defaults or not sys.stdin.isatty()) else _choose_preset()
    if preset not in PRESETS:
        raise typer.BadParameter(f"unknown preset '{preset}' (choose from {', '.join(PRESETS)})")
    user_defaults = {**smart_defaults(dest), **PRESETS[preset]}
    # Docker is required only when known answers select the Dockerfile or the sandbox; `doctor` re-checks later
    if not _print_checks("Environment", environment_checks(need_docker=needs_docker({**user_defaults, **answers}))):
        raise typer.Exit(1)

    if answers.get("dep_source", user_defaults.get("dep_source")) == "local":
        siblings = (dest / str(answers.get("siblings_dir", user_defaults.get("siblings_dir", "..")))).resolve()
        with_graph = bool(answers.get("with_graph", user_defaults.get("with_graph", False)))
        if not _print_checks("Local checkouts", sibling_checks(siblings, with_graph=with_graph)):
            console.print("[yellow]Pass -d dep_source=git to use git sources instead.[/yellow]")

    try:
        run_copy(
            template,
            dest,
            data=answers,
            user_defaults=user_defaults,
            vcs_ref=ref,
            defaults=defaults,
            unsafe=True,
            cleanup_on_error=False,
        )
    except (ValueError, CopierError) as exc:
        console.print(f"[red]✗ {exc}[/red]")
        raise typer.Exit(1) from exc


@app.command()
def update(
    path: Annotated[Path, typer.Argument(help="Project directory")] = Path("."),
    data: DataOption = None,
    ask: Annotated[list[str] | None, typer.Option("--ask", help="Re-ask this question (repeatable)")] = None,
    reask_all: Annotated[bool, typer.Option("--reask", help="Re-ask every question")] = False,
    ref: Annotated[str | None, typer.Option("--ref", help="Template git ref; default: latest tag")] = None,
    skip_setup: Annotated[bool, typer.Option("--skip-setup", help="Do not run setup tasks this time")] = False,
) -> None:
    """Apply template changes (and changed answers) to an existing project via a 3-way merge."""
    from copier import run_update

    if not (path / ANSWERS_FILE).is_file():
        console.print(f"[red]{path / ANSWERS_FILE} not found — not a project generated by this template.[/red]")
        raise typer.Exit(1)
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=path, capture_output=True, text=True, check=False)
    if dirty.stdout.strip():
        console.print("[red]Commit or stash your changes first — copier update needs a clean git tree.[/red]")
        raise typer.Exit(1)

    try:
        run_update(
            path,
            data=parse_data(data),
            skip_tasks=skip_setup,
            ask=ask or (),
            skip_answered=not reask_all,
            defaults=not reask_all and not ask,
            vcs_ref=ref,
            overwrite=True,
            unsafe=True,
            conflict="inline",
        )
    except (ValueError, CopierError) as exc:
        console.print(f"[red]✗ {exc}[/red]")
        raise typer.Exit(1) from exc


@app.command()
def doctor(path: Annotated[Path, typer.Argument(help="Project directory")] = Path(".")) -> None:
    """Check tools, local checkouts, then run `cli info doctor` and `cli skills sync --check` in the project."""
    answers_path = path / ANSWERS_FILE
    answers = yaml.safe_load(answers_path.read_text()) if answers_path.is_file() else {}
    ok = _print_checks("Environment", environment_checks(need_docker=needs_docker(answers)))
    if answers.get("dep_source") == "local":
        siblings = (path / answers.get("siblings_dir", "..")).resolve()
        ok &= _print_checks("Local checkouts", sibling_checks(siblings, with_graph=bool(answers.get("with_graph"))))
    if not answers:
        console.print(f"[yellow]No {ANSWERS_FILE} in {path} — skipping project checks.[/yellow]")
    else:
        for cmd in (["uv", "run", "cli", "info", "doctor"], ["uv", "run", "cli", "skills", "sync", "--check"]):
            console.rule(" ".join(cmd))
            ok &= subprocess.run(cmd, cwd=path, check=False).returncode == 0
    raise typer.Exit(0 if ok else 1)


@app.command()
def presets() -> None:
    """List the available presets."""
    for name, help_text in PRESET_HELP.items():
        console.print(f"[bold]{name:<9}[/bold] {help_text}  [dim]{PRESETS[name] or ''}[/dim]")
