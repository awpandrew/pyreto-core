"""Package metadata tests."""

import re
from pathlib import Path

import pyreto


def test_version_matches_pyproject():
    """pyproject.toml and pyreto.__version__ stay in sync."""
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    match = re.search(r'^version = "([^"]+)"', pyproject.read_text(encoding="utf-8"), re.MULTILINE)
    assert match is not None
    assert pyreto.__version__ == match.group(1)
