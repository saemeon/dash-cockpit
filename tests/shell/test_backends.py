"""The lazy backends: a failed load is tried again after a cool-down."""

import logging

from dash_cockpit.core.backend import Lazy, as_backend
from dash_cockpit.shell.backends import Backends

WALK = as_backend(
    {
        "id": "walk",
        "title": "Walk",
        "groups": {"g": {"label": "G", "controls": []}},
        "views": {"v": {"label": "V", "run": lambda values, context: []}},
    }
)


def test_a_failed_load_is_retried_after_the_cool_down(caplog):
    now = [100.0]
    calls = []

    def load():
        calls.append(now[0])
        if len(calls) == 1:
            raise RuntimeError("database down")
        return WALK

    found = Backends({}, {"walk": Lazy("walk", load)}, retry=30.0, clock=lambda: now[0])
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        assert found.get("walk") is None
    assert "database down" in found.failure("walk") and not found.pending("walk")
    # within the cool-down: no new attempt
    now[0] = 129.0
    assert found.get("walk") is None and calls == [100.0]
    # after it: one new attempt, which loads the backend and clears the failure
    now[0] = 130.0
    assert found.get("walk") == WALK and calls == [100.0, 130.0]
    assert found.failure("walk") is None and found["walk"] == WALK
