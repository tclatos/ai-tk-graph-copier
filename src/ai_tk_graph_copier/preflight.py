"""Environment checks run before generating or updating a project."""

import shutil
import subprocess
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

Status = Literal["pass", "warn", "fail"]


class Check(BaseModel):
    """Result of one pre-flight check."""

    name: str
    status: Status
    detail: str


def _tool_check(name: str, *, required: bool, hint: str) -> Check:
    path = shutil.which(name)
    if path:
        return Check(name=name, status="pass", detail=path)
    return Check(name=name, status="fail" if required else "warn", detail=f"not found — {hint}")


def _python_check() -> Check:
    if not shutil.which("uv"):
        return Check(name="python 3.12", status="warn", detail="skipped (uv missing)")
    proc = subprocess.run(["uv", "python", "find", "3.12"], capture_output=True, text=True, check=False)
    if proc.returncode == 0:
        return Check(name="python 3.12", status="pass", detail=proc.stdout.strip())
    return Check(name="python 3.12", status="warn", detail="not installed — `uv sync` will download it")


def find_siblings(start: Path) -> Path | None:
    """Return the closest directory (``start`` or a parent) that contains a ``genai-tk`` checkout."""
    for candidate in [start, *start.parents]:
        if (candidate / "genai-tk" / "pyproject.toml").is_file():
            return candidate
    return None


def sibling_checks(siblings_dir: Path, *, with_graph: bool) -> list[Check]:
    """Check that local editable checkouts exist where ``pyproject.toml`` will point."""
    repos = ["genai-tk", "genai-graph"] if with_graph else ["genai-tk"]
    checks = []
    for repo in repos:
        path = siblings_dir / repo
        ok = (path / "pyproject.toml").is_file()
        checks.append(
            Check(
                name=f"checkout {repo}",
                status="pass" if ok else "fail",
                detail=str(path) if ok else f"missing at {path} — git clone https://github.com/tclatos/{repo}",
            )
        )
    return checks


def needs_docker(answers: dict[str, object]) -> bool:
    """Return True when the chosen options need Docker: the Dockerfile or the aio-sandbox extra."""
    extras = answers.get("extras")
    selected = [extras] if isinstance(extras, str) else extras if isinstance(extras, list) else []
    return bool(answers.get("use_docker")) or "aio-sandbox" in selected


def environment_checks(*, need_docker: bool = False) -> list[Check]:
    """Return the tool checks needed to generate and set up a project.

    Docker is only required when ``need_docker`` is set; otherwise a missing Docker is a warning.
    """
    return [
        _tool_check("uv", required=True, hint="install from https://docs.astral.sh/uv/"),
        _tool_check("git", required=True, hint="required by copier and uv git sources"),
        _python_check(),
        _tool_check("just", required=False, hint="optional task runner (https://just.systems)"),
        _tool_check("docker", required=need_docker, hint="needed only for the Docker image or the sandbox"),
    ]
