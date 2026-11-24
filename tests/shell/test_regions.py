"""Regions: the groups whose controls show on every page, by node id; a shell option, unknown to the core."""

import pytest

from dash_cockpit.shell.regions import (
    COLLAPSIBLE,
    REGIONS,
    as_collapsed,
    as_regions,
    in_region,
)


def test_regions_place_groups_by_node_id_and_only_known_regions():
    state = {
        "v": 1,
        "nodes": [
            {"id": "q-1", "backend": "b", "group": "question", "values": {}},
            {"id": "s-1", "backend": "b", "group": "slice", "values": {}},
            {"id": "q-2", "backend": "b", "view": "net", "parent": "q-1", "values": {}},
        ],
    }
    assert REGIONS == ("left", "top", "bottom", "right")
    found = as_regions({"s-1": "left", "q-1": "left"}, state)
    # the order given, not the state's
    assert in_region(found, "left") == ["s-1", "q-1"] and in_region(found, "top") == []
    assert as_regions(None, state) == {}
    for bad, message in (
        ({"x-1": "left"}, "no node 'x-1'"),
        ({"q-2": "left"}, "is a tile"),
        ({"q-1": "middle"}, "region 'middle'"),
        (["q-1"], "mapping"),
    ):
        with pytest.raises(ValueError, match=message):
            as_regions(bad, state)


def test_collapsed_names_the_regions_that_start_collapsed():
    assert COLLAPSIBLE == ("left", "bottom", "right")
    assert as_collapsed(None) == frozenset()
    assert as_collapsed(["bottom", "right"]) == {"bottom", "right"}
    # the top band never collapses; a bare string is no list of regions
    for bad in (["top"], ["middle"], "bottom", [1]):
        with pytest.raises(ValueError, match="collapsed"):
            as_collapsed(bad)
