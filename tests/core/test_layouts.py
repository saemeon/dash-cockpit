"""Layout templates: a group's ``layouts``, a tile's ``area``, the node's ``layout``, read and written in links."""

import pytest

from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.saved import decode_link, encode_link, read_state
from dash_cockpit.core.state import area, set_layout, template


def _run(values, context):
    return [{"kind": "text", "data": "x"}]


BACKEND = as_backend(
    {
        "id": "b",
        "groups": {
            "g": {
                "label": "G",
                "layouts": {
                    "wide": ["head head", "left right"],
                    "tall": [["head"], ["left"], ["right"]],
                },
            },
            "plain": {"label": "P"},
        },
        "views": {
            "head": {"label": "H", "run": _run},
            "left": {"label": "L", "run": _run, "area": "left"},
            "other": {"label": "O", "run": _run, "area": "right"},
        },
    }
)
BACKENDS = {"b": BACKEND}


def test_layouts_are_read_as_rows_of_names():
    assert BACKEND.groups["g"].layouts == {
        "wide": (("head", "head"), ("left", "right")),
        "tall": (("head",), ("left",), ("right",)),
    }
    assert BACKEND.groups["plain"].layouts == {}


@pytest.mark.parametrize(
    ("layouts", "message"),
    [
        ({"x": ["a b", "a"]}, "same length"),
        ({"x": ["a b a"]}, "not a rectangle"),
        ({"x": ["a b", "b a"]}, "not a rectangle"),
        ({"x": ["a 1b"]}, "cells are area names"),
        ({"x": []}, "rows of area names"),
        ({"1x": ["a"]}, "a name matching"),
        (["a"], "mapping"),
    ],
)
def test_a_layout_that_is_no_rectangle_of_areas_is_refused(layouts, message):
    with pytest.raises(ValueError, match=message):
        as_backend(
            {
                "id": "b",
                "groups": {"g": {"label": "G", "layouts": layouts}},
                "views": {},
            }
        )
    with pytest.raises(ValueError, match="area"):
        as_backend({"id": "b", "views": {"v": {"run": _run, "area": "no spaces"}}})


def test_a_tiles_area_and_a_groups_template():
    assert [
        area({"backend": "b", "view": v}, BACKENDS) for v in ("head", "left", "other")
    ] == ["head", "left", "right"]
    assert area({"backend": "b", "view": "head", "area": "right"}, BACKENDS) == "right"
    assert (
        area({"backend": "b", "view": "head", "area": "not valid"}, BACKENDS) == "head"
    )
    group = {"id": "b-1", "backend": "b", "group": "g", "values": {}}
    assert template(group, BACKENDS)[0] == "wide"
    assert template({**group, "layout": "tall"}, BACKENDS)[0] == "tall"
    assert template({**group, "layout": "gone"}, BACKENDS)[0] == "wide"
    assert template({**group, "group": "plain"}, BACKENDS) is None
    assert template({"backend": "b", "view": "head"}, BACKENDS) is None


def test_set_layout_and_a_link_round_trip():
    state = {
        "v": 1,
        "nodes": [
            {"id": "b-1", "backend": "b", "group": "g", "values": {}},
            {
                "id": "b-2",
                "backend": "b",
                "view": "head",
                "parent": "b-1",
                "area": "left",
                "values": {},
            },
        ],
    }
    assert set_layout(state, "b-1", "gone", BACKENDS) is state
    assert set_layout(state, "b-2", "tall", BACKENDS) is state
    chosen = set_layout(state, "b-1", "tall", BACKENDS)
    assert chosen["nodes"][0]["layout"] == "tall" and "layout" not in state["nodes"][0]
    found, _, notes = decode_link(encode_link(chosen, BACKENDS))
    assert (
        notes == []
        and found["nodes"][0]["layout"] == "tall"
        and found["nodes"][1]["area"] == "left"
    )
    # an invalid name is dropped on reading
    read, _ = read_state(
        {
            "v": 1,
            "nodes": [
                {
                    "id": "b-1",
                    "backend": "b",
                    "group": "g",
                    "layout": "a b",
                    "values": {},
                },
                {"id": "b-2", "backend": "b", "view": "head", "area": 3, "values": {}},
            ],
        }
    )
    assert "layout" not in read["nodes"][0] and "area" not in read["nodes"][1]
