"""Fixtures of the shell tests."""

import pytest
from shell_helpers import load_example


@pytest.fixture
def example() -> object:
    return load_example("backend")
