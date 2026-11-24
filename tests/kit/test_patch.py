"""``kit.patch.changes``: a state's change as a ``dash.Patch`` of the nodes it touches, else the whole state."""

import sys
from pathlib import Path

from dash import no_update

from dash_cockpit.kit.patch import changes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))
from shell_helpers import applied

BEFORE = {
    "v": 1,
    "nodes": [
        {"id": "a-1", "backend": "a", "group": "g", "values": {"x": 1, "y": 2}},
        {"id": "a-2", "backend": "a", "view": "v", "parent": "a-1", "values": {}},
    ],
}


def _ops(found: object) -> list[tuple[str, list]]:
    data = found.to_plotly_json()
    return [(op["operation"], op["location"]) for op in data["operations"]]


def test_no_change_is_no_update():
    assert changes(BEFORE, BEFORE) is no_update
    assert changes(BEFORE, {**BEFORE}) is no_update


def test_a_value_set_and_one_dropped_are_two_operations():
    after = {
        **BEFORE,
        "nodes": [
            {**BEFORE["nodes"][0], "values": {"x": 5}},
            {**BEFORE["nodes"][1], "layout": "tall"},
        ],
    }
    found = changes(BEFORE, after)
    assert _ops(found) == [
        ("Assign", ["nodes", 0, "values", "x"]),
        ("Delete", ["nodes", 0, "values", "y"]),
        ("Assign", ["nodes", 1, "layout"]),
    ]
    assert applied(BEFORE, found.to_plotly_json()) == after


def test_nodes_added_moved_or_another_key_send_the_whole_state():
    added = {**BEFORE, "nodes": [*BEFORE["nodes"], {"id": "a-3", "backend": "a"}]}
    moved = {**BEFORE, "nodes": BEFORE["nodes"][::-1]}
    laid = {**BEFORE, "layout": {"a-2": [0, 0, 1, 1]}}
    for after in (added, moved, laid):
        assert changes(BEFORE, after) is after
