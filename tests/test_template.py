"""Render the template for representative answer sets and check the generated project."""

import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml
from copier import run_copy

BASE = {"project_name": "Demo App", "run_setup": False}


def render(template_src: str, dest: Path, **answers: object) -> Path:
    run_copy(template_src, dest, data={**BASE, **answers}, defaults=True, unsafe=True, quiet=True)
    return dest


@pytest.mark.parametrize(
    ("answers", "present", "absent"),
    [
        (
            {"project_type": "agent"},
            ["config/agents.yaml", "demo_app/tools/example_tool.py", "skills/custom/getting-started/SKILL.md"],
            ["config/workflows.yaml", "demo_app/flows", "demo_app/adapter.py", "Dockerfile"],
        ),
        (
            {"project_type": "workflow", "extras": []},
            ["config/workflows.yaml", "demo_app/flows/example_flow.py"],
            ["config/agents.yaml", "config/webapp.yaml", "demo_app/ui", "skills/custom/getting-started"],
        ),
        (
            {"project_type": "both", "with_graph": True, "use_docker": True, "ide": ["claude", "cursor"]},
            ["config/bench.yaml", "demo_app/adapter.py", "Dockerfile", "CLAUDE.md", ".cursor/rules/project.mdc"],
            [".github/copilot-instructions.md"],
        ),
        ({"use_ci": False}, [".copier-answers.yml", "justfile"], [".github/workflows/ci.yml"]),
    ],
)
def test_generated_files(template_src: str, tmp_path: Path, answers: dict, present: list, absent: list) -> None:
    out = render(template_src, tmp_path / "p", **answers)
    assert [p for p in present if not (out / p).exists()] == []
    assert [p for p in absent if (out / p).exists()] == []


@pytest.mark.parametrize("project_type", ["agent", "workflow", "both"])
def test_generated_code_is_lint_clean(template_src: str, tmp_path: Path, project_type: str) -> None:
    out = render(template_src, tmp_path / "p", project_type=project_type, with_graph=True)
    ruff = shutil.which("ruff")
    assert ruff, "ruff is a dev dependency"
    for args in (["check", "--no-cache", "."], ["format", "--check", "--no-cache", "."]):
        proc = subprocess.run([ruff, *args], cwd=out, capture_output=True, text=True, check=False)
        assert proc.returncode == 0, proc.stdout + proc.stderr


@pytest.mark.parametrize(
    ("answers", "expected_sources"),
    [
        (
            {"dep_source": "git", "genai_tk_ref": "v1.2"},
            {"genai-tk": {"git": "https://github.com/tclatos/genai-tk", "rev": "v1.2"}},
        ),
        (
            {"dep_source": "local", "siblings_dir": "../..", "with_graph": True},
            {
                "genai-tk": {"path": "../../genai-tk", "editable": True},
                "genai-graph": {"path": "../../genai-graph", "editable": True},
            },
        ),
    ],
)
def test_dependency_sources(template_src: str, tmp_path: Path, answers: dict, expected_sources: dict) -> None:
    pyproject = tomllib.loads(render(template_src, tmp_path / "p", **answers).joinpath("pyproject.toml").read_text())
    assert pyproject["tool"]["uv"]["sources"] == expected_sources


def test_extras_are_forwarded(template_src: str, tmp_path: Path) -> None:
    out = render(template_src, tmp_path / "p", with_graph=True, extras=["streamlit", "deerflow", "linkml"])
    deps = tomllib.loads((out / "pyproject.toml").read_text())["project"]["dependencies"]
    assert deps == ["genai-tk[streamlit,deerflow,linkml]", "genai-graph[deerflow,linkml]"]


@pytest.mark.parametrize(
    ("provider", "default_llm", "key"),
    [
        ("openrouter", "gpt-4.1-mini@openrouter", "OPENROUTER_API_KEY"),
        ("anthropic", "claude-sonnet-4.5@anthropic", "ANTHROPIC_API_KEY"),
    ],
)
def test_llm_provider_preset(template_src: str, tmp_path: Path, provider: str, default_llm: str, key: str) -> None:
    out = render(template_src, tmp_path / "p", llm_provider=provider)
    conf = yaml.safe_load((out / "config/app_conf.yaml").read_text())
    assert conf[":profiles"]["local"]["llm"]["models"]["default"] == default_llm
    assert f"{key}=" in (out / ".env.example").read_text()


def test_skills_manifest_lists_selected_tiers(template_src: str, tmp_path: Path) -> None:
    out = render(template_src, tmp_path / "p", with_graph=True, skill_tiers=["runtime"])
    assert yaml.safe_load((out / "skills.yaml").read_text())["sources"] == [
        {"package": "genai_tk", "tiers": ["runtime"]},
        {"package": "genai_graph", "tiers": ["runtime"]},
    ]


def test_answers_file_records_choices(template_src: str, tmp_path: Path) -> None:
    out = render(template_src, tmp_path / "p", project_type="workflow")
    answers = yaml.safe_load((out / ".copier-answers.yml").read_text())
    assert (answers["project_type"], answers["package_name"]) == ("workflow", "demo_app")


@pytest.mark.parametrize("name", ["1bad", "Bad-Name"])
def test_invalid_package_name_rejected(template_src: str, tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError):
        render(template_src, tmp_path / "p", package_name=name)


@pytest.mark.slow
def test_local_project_installs_and_passes_its_tests(template_src: str, tmp_path: Path) -> None:
    siblings = Path(template_src).parent
    if not (siblings / "genai-tk" / "pyproject.toml").is_file():
        pytest.skip("needs a ../genai-tk checkout")
    out = tmp_path / "e2e"
    run_copy(
        template_src,
        out,
        data={"project_name": "E2E", "project_type": "both", "dep_source": "local", "siblings_dir": str(siblings)},
        defaults=True,
        unsafe=True,
        quiet=True,
    )
    assert (out / "skills/runtime").is_dir()
    for cmd in (["uv", "run", "pytest", "-q"], ["uv", "run", "cli", "skills", "sync", "--check"]):
        proc = subprocess.run(cmd, cwd=out, capture_output=True, text=True, check=False)
        assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-3000:]


def test_update_enabling_a_feature_adds_its_files(template_src: str, tmp_path: Path) -> None:
    from copier import run_update

    out = tmp_path / "p"
    run_copy(
        template_src,
        out,
        data={**BASE, "project_type": "agent"},
        defaults=True,
        unsafe=True,
        quiet=True,
        vcs_ref="HEAD",
    )
    for cmd in (["git", "add", "-A"], ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"]):
        subprocess.run(cmd, cwd=out, check=True)
    run_update(
        out, data={"project_type": "both"}, defaults=True, overwrite=True, unsafe=True, quiet=True, vcs_ref="HEAD"
    )
    assert (out / "demo_app/flows/example_flow.py").is_file()
