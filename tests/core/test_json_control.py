"""The ``json`` control: an object or a list, capped and coerced, kept in links and presets."""

import pytest

from dash_cockpit.core.backend import as_backend, check_backend
from dash_cockpit.core.controls import (
    JSON_DEPTH,
    JSON_SIZE,
    Control,
    coerce_one,
    controls_of,
    default,
)
from dash_cockpit.core.saved import decode_link, encode_link, read_preset, write_preset
from dash_cockpit.core.state import handle_event, resolve


def _pins(value):
    return (
        None
        if all(isinstance(v, int | float) for v in value.values())
        else "pins are numbers"
    )


PINS = controls_of(
    [
        {
            "key": "pins",
            "label": "Pins",
            "kind": "json",
            "default": {},
            "hidden": True,
            "validate": _pins,
        }
    ]
)[0]
ANY = controls_of([{"key": "any", "label": "Any", "kind": "json"}])[0]


def test_a_json_value_is_coerced():
    assert coerce_one(PINS, {"a": 1.5, "b": 2}) == ({"a": 1.5, "b": 2}, None)
    assert coerce_one(ANY, [{"x": [1, 2]}, "y"]) == ([{"x": [1, 2]}, "y"], None)
    assert coerce_one(ANY, ({"t": (1, 2)},)) == ([{"t": [1, 2]}], None)
    assert coerce_one(ANY, '{"from": "text"}') == ({"from": "text"}, None)
    assert coerce_one(ANY, None) == ({}, None) and default(ANY) == {}
    assert coerce_one(PINS, {"a": "high"}) == ({}, "Pins: pins are numbers")
    assert coerce_one(ANY, 3) == ({}, "Any: 3 is not a JSON object or list")
    assert coerce_one(ANY, "{not json") == ({}, "Any: not JSON")
    assert coerce_one(ANY, {"x": float("nan")}) == ({}, "Any: not JSON")
    assert coerce_one(ANY, {"x": object()}) == ({}, "Any: not JSON")
    assert coerce_one(ANY, {"x": "y" * JSON_SIZE}) == (
        {},
        f"Any: over {JSON_SIZE} characters",
    )
    deep: object = 1
    for _ in range(JSON_DEPTH + 1):
        deep = [deep]
    assert coerce_one(ANY, deep) == ({}, f"Any: nested deeper than {JSON_DEPTH}")
    # a check that raises: a problem, never a crash
    raising = Control("r", "R", "json", validate=lambda value: 1 / 0)
    assert coerce_one(raising, {"a": 1}) == ({}, "R: not valid (ZeroDivisionError)")


def test_validate_belongs_to_json_controls():
    with pytest.raises(ValueError, match="validate"):
        controls_of([{"key": "n", "label": "N", "kind": "number", "validate": _pins}])
    with pytest.raises(ValueError, match="validate"):
        controls_of([{"key": "j", "label": "J", "kind": "json", "validate": 3}])


def _run(values, context):
    return [{"kind": "text", "data": repr(values["pins"])}]


def _event(values, event, context):
    return {"pins": {**values["pins"], event["source"]: 1}}


BACKEND = as_backend(
    {
        "id": "j",
        "groups": {"g": {"label": "G", "controls": [PINS], "on_event": _event}},
        "views": {"v": {"label": "V", "run": _run}},
    }
)
BACKENDS = {"j": BACKEND}
STATE = {
    "v": 1,
    "nodes": [
        {"id": "j-1", "backend": "j", "group": "g", "values": {}},
        {"id": "j-2", "backend": "j", "view": "v", "parent": "j-1", "values": {}},
    ],
}


def test_a_json_value_written_by_an_event_round_trips_in_links_and_presets():
    assert check_backend(BACKEND) == []
    state, notes = handle_event(
        STATE, "j-1", {"type": "action", "source": "a", "data": 1}, BACKENDS
    )
    assert notes == [] and state["nodes"][0]["values"] == {"pins": {"a": 1}}
    for follow in (False, True):
        found, _, notes = decode_link(
            encode_link(state, BACKENDS, follow_defaults=follow)
        )
        assert notes == [] and found["nodes"][0]["values"] == {"pins": {"a": 1}}
    preset, notes = read_preset(write_preset(state, BACKENDS, group="team", name="p"))
    assert notes == [] and preset["state"]["nodes"][0]["values"] == {"pins": {"a": 1}}
    # a value that fails its check: the default and a note when resolved
    bad = {
        **STATE,
        "nodes": [
            {**STATE["nodes"][0], "values": {"pins": {"a": "x"}}},
            STATE["nodes"][1],
        ],
    }
    assert resolve(bad, "j-2", BACKENDS) == ({"pins": {}}, ["Pins: pins are numbers"])
