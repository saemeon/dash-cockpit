"""References: a group's ref control names another group node; views get its values and shared step."""

import ast

import pytest

from dash_cockpit.core.backend import as_backend, check_backend
from dash_cockpit.core.controls import Control, coerce_one
from dash_cockpit.core.shared import Memo
from dash_cockpit.core.state import (
    handle_event,
    ref_choices,
    reference,
    reference_key,
    run_node,
    set_values,
)

PREPARED: list[int] = []


def _prepare(values, context):
    PREPARED.append(values["n"])
    return values["n"] * 10


def _run(values, context):
    return [{"kind": "text", "data": repr((values, context["reference"]))}]


def _on_event(values, event, context):
    return {"compare": "s-9"} if event["type"] == "action" else {}


SCENARIO = [
    {"key": "n", "label": "N", "kind": "number", "default": 1},
    {"key": "compare", "label": "Compare with", "kind": "ref"},
    {"key": "go", "label": "Compare", "kind": "action"},
]
BACKEND = {
    "id": "s",
    "title": "S",
    "groups": {
        "scenario": {
            "label": "Scenario",
            "controls": SCENARIO,
            "prepare": _prepare,
            "on_event": _on_event,
        },
        "other": {"label": "Other"},
    },
    "views": {
        "v": {
            "label": "V",
            "run": _run,
            "controls": [{"key": "log", "label": "Log", "kind": "switch"}],
        }
    },
}
BACKENDS = {"s": as_backend(BACKEND)}


def _state(compare="s-9"):
    return {
        "v": 1,
        "nodes": [
            {
                "id": "s-1",
                "backend": "s",
                "group": "scenario",
                "values": {"n": 1, "compare": compare},
            },
            {
                "id": "s-2",
                "backend": "s",
                "view": "v",
                "parent": "s-1",
                "values": {"log": True},
            },
            {
                "id": "s-9",
                "backend": "s",
                "group": "scenario",
                "title": "Baseline",
                "values": {"n": 5, "compare": "s-1"},
            },
            {"id": "s-8", "backend": "s", "group": "other", "values": {}},
        ],
    }


def test_a_tile_gets_its_reference_values_and_shared_step():
    PREPARED.clear()
    found, notes = reference(_state(), "s-2", BACKENDS, memo=Memo())
    # the tile's own settings apply; the group values are the reference's; its own reference is not followed
    assert (
        found
        == {
            "node": "s-9",
            "values": {"n": 5, "compare": "s-1", "log": True},
            "shared": 50,
        }
        and notes == []
    )
    context = ast.literal_eval(run_node(_state(), "s-2", BACKENDS)[0]["data"])[1]
    assert context["node"] == "s-9" and context["shared"] == 50


def test_an_owned_key_applies_to_the_reference_too():
    state = set_values(_state(), "s-2", {"n": 3})
    found, _ = reference(state, "s-2", BACKENDS)
    # the shared step stays the reference group's, as a tile that owns a key keeps its group's
    assert found["values"]["n"] == 3 and found["shared"] == 50


def test_no_reference_or_one_that_names_no_such_group():
    assert reference(_state(""), "s-2", BACKENDS) == (None, [])
    for target, part in (
        ("gone", "no group 'gone'"),
        ("s-2", "no group 's-2'"),
        ("s-8", "no group 's-8'"),
        ("s-1", "own chain"),
    ):
        found, notes = reference(_state(target), "s-2", BACKENDS)
        assert found is None and part in notes[0]
    # the note reaches the tile, the view runs with None
    elements = run_node(_state("gone"), "s-2", BACKENDS)
    assert "None)" in elements[0]["data"] and "no group 'gone'" in elements[-1]["data"]


def test_choices_are_groups_like_the_holder_outside_the_own_chain():
    assert [n["id"] for n in ref_choices(_state(), "s-2", BACKENDS)] == ["s-9"]
    assert [n["id"] for n in ref_choices(_state(), "s-9", BACKENDS)] == ["s-1"]


def test_the_key_follows_the_reference_group():
    state = _state()
    assert reference_key(
        set_values(state, "s-9", {"n": 6}), "s-2", BACKENDS
    ) != reference_key(state, "s-2", BACKENDS)
    assert reference_key(_state(""), "s-2", BACKENDS) is None


def test_on_event_sets_the_reference_in_the_holder_never_in_the_reference():
    state, _ = handle_event(
        _state(""), "s-1", {"type": "action", "source": "go", "data": 1}, BACKENDS
    )
    assert (
        state["nodes"][0]["values"]["compare"] == "s-9"
        and state["nodes"][2]["values"] == _state()["nodes"][2]["values"]
    )


def test_a_ref_value_is_a_node_id_or_none():
    control = Control("compare", "Compare with", "ref")
    assert coerce_one(control, "s-9") == ("s-9", None) and coerce_one(
        control, None
    ) == ("", None)
    assert coerce_one(control, "no such id!")[0] == "" and coerce_one(control, 3)[1]


@pytest.mark.parametrize(
    ("groups", "views", "problem"),
    [
        (
            {
                "a": {
                    "label": "A",
                    "controls": [{"key": "r", "label": "R", "kind": "ref"}],
                },
                "b": {
                    "label": "B",
                    "controls": [{"key": "q", "label": "Q", "kind": "ref"}],
                },
            },
            {},
            "at most one ref control",
        ),
        (
            {},
            {
                "w": {
                    "label": "W",
                    "run": _run,
                    "controls": [{"key": "r", "label": "R", "kind": "ref"}],
                }
            },
            "belongs to a group",
        ),
    ],
)
def test_ref_controls_are_checked(groups, views, problem):
    backend = as_backend(
        {
            "id": "x",
            "title": "X",
            "groups": groups,
            "views": {"v": {"label": "V", "run": _run}, **views},
        }
    )
    assert any(problem in p for p in check_backend(backend))
