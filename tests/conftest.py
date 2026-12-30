"""Shared pytest helpers."""

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent


@pytest.fixture(scope="session")
def verilog_program():
    """Build the program behind apply(), so the tests always use the newest Verilog."""
    result = subprocess.run(["make", "-C", "sim"], cwd=REPO, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
