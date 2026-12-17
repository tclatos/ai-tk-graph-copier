from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from ai_tk_graph_copier.cli import app, parse_data, smart_defaults
from ai_tk_graph_copier.preflight import needs_docker, sibling_checks


def test_parse_data_reads_yaml_values() -> None:
    assert parse_data(["extras=[streamlit, docling]", "with_graph=true", "project_name=My App"]) == {
        "extras": ["streamlit", "docling"],
        "with_graph": True,
        "project_name": "My App",
    }


def test_parse_data_rejects_missing_equals() -> None:
    with pytest.raises(typer.BadParameter):
        parse_data(["extras"])


def _checkout(path: Path) -> None:
    path.mkdir(parents=True)
    (path / "pyproject.toml").write_text("[project]\n")


def test_smart_defaults_detect_sibling_checkouts(tmp_path: Path) -> None:
    _checkout(tmp_path / "genai-tk")
    defaults = smart_defaults(tmp_path / "work" / "new-app")
    assert (defaults["dep_source"], defaults["siblings_dir"]) == ("local", "../..")


def test_smart_defaults_without_checkouts_keep_template_default(tmp_path: Path) -> None:
    assert "dep_source" not in smart_defaults(tmp_path / "new-app")


def test_sibling_checks_flag_missing_graph(tmp_path: Path) -> None:
    _checkout(tmp_path / "genai-tk")
    assert [c.status for c in sibling_checks(tmp_path, with_graph=True)] == ["pass", "fail"]


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        ({}, False),
        ({"extras": ["streamlit"]}, False),
        ({"use_docker": True}, True),
        ({"extras": ["streamlit", "aio-sandbox"]}, True),
        ({"extras": "aio-sandbox"}, True),
    ],
)
def test_needs_docker_only_for_dockerfile_or_sandbox(answers: dict[str, object], expected: bool) -> None:
    assert needs_docker(answers) is expected


def test_update_refuses_non_template_project(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["update", str(tmp_path)])
    assert result.exit_code == 1
    assert ".copier-answers.yml" in result.output


@pytest.mark.parametrize(("folder", "name"), [("rfq-analyst", "Rfq Analyst"), ("MyApp", "MyApp")])
def test_smart_defaults_derive_project_name(tmp_path: Path, folder: str, name: str) -> None:
    assert smart_defaults(tmp_path / folder)["project_name"] == name
