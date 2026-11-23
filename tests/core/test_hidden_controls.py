"""Hidden controls: held, coerced, written and saved like the others, never offered as "Own"."""

import dataclasses

import pytest

from dash_cockpit.core import saved
from dash_cockpit.core.controls import Control, coerce, controls_of
from dash_cockpit.core.state import handle_event, inherited, resolve, set_values, write

FOCUS = Control("focus", "Focus", "select", options={"a": "A", "b": "B"}, hidden=True)


def _with_focus(backends: dict) -> dict:
    """Return the backends with a hidden ``focus`` in the series group, set by the line's events."""
    walk = backends["walk"]
    series = dataclasses.replace(
        walk.groups["series"], controls=(*walk.groups["series"].controls, FOCUS)
    )
    line = dataclasses.replace(
        walk.views["line"],
        on_event=lambda values, event, context: {"focus": event["data"]},
    )
    return {
        **backends,
        "walk": dataclasses.replace(
            walk, groups={"series": series}, views={**walk.views, "line": line}
        ),
    }


def test_controls_of_reads_hidden_and_refuses_a_non_bool():
    assert (
        controls_of([{"key": "a", "label": "A", "kind": "switch", "hidden": True}])[
            0
        ].hidden
        is True
    )
    assert (
        controls_of([{"key": "a", "label": "A", "kind": "switch"}])[0].hidden is False
    )
    with pytest.raises(ValueError, match="hidden"):
        controls_of([{"key": "a", "label": "A", "kind": "switch", "hidden": "yes"}])


def test_a_hidden_value_is_coerced():
    assert coerce([FOCUS], {"focus": "z"}) == (
        {"focus": "a"},
        ["Focus: 'z' is not an option"],
    )
    assert coerce([FOCUS], {"focus": "b"}) == ({"focus": "b"}, [])


def test_a_hidden_value_is_in_force_and_written_by_events(state, backends):
    found = _with_focus(backends)
    assert resolve(state, "walk-2", found)[0]["focus"] == "a"
    changed, notes = handle_event(
        state, "walk-2", {"type": "click", "source": "x", "data": "b"}, found
    )
    assert notes == [] and resolve(changed, "walk-2", found)[0]["focus"] == "b"
    assert (
        next(n for n in changed["nodes"] if n["id"] == "walk-1")["values"]["focus"]
        == "b"
    )


def test_a_hidden_control_is_not_offered_as_own(state, backends):
    found = _with_focus(backends)
    assert "focus" not in [c.key for c in inherited(state, "walk-4", found)]
    assert [c.key for c in inherited(state, "walk-4", found)] == [
        "seed",
        "months",
        "trend",
        "noise",
    ]
    # a tile that holds it all the same (from a link) takes the writes itself
    held = set_values(state, "walk-2", {"focus": "a"})
    nodes = {
        n["id"]: n["values"]
        for n in write(held, "walk-2", {"focus": "b"}, found)[0]["nodes"]
    }
    assert nodes["walk-2"]["focus"] == "b" and "focus" not in nodes["walk-1"]


def test_a_hidden_value_is_kept_in_links_and_presets(state, backends):
    found = _with_focus(backends)
    state = set_values(state, "walk-1", {"focus": "b"})
    for follow in (False, True):
        decoded, _, notes = saved.decode_link(
            saved.encode_link(state, found, follow_defaults=follow)
        )
        assert notes == [] and resolve(decoded, "walk-2", found)[0]["focus"] == "b"
    preset, notes = saved.read_preset(
        saved.write_preset(state, found, group="walk-1", name="p")
    )
    assert notes == [] and resolve(preset["state"], "walk-2", found)[0]["focus"] == "b"
    # pinned: written at its default too; sparse: only when it differs
    assert (
        saved.pin(set_values(state, "walk-1", {"focus": None}), found)["nodes"][0][
            "values"
        ]["focus"]
        == "a"
    )
    assert (
        "focus"
        not in saved.sparse(set_values(state, "walk-1", {"focus": None}), found)[
            "nodes"
        ][0]["values"]
    )
