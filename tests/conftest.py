from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def template_src() -> str:
    return str(REPO_ROOT)
