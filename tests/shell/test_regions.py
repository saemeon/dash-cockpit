"""Regions: the groups whose controls show on every page, by node id; a shell option, unknown to the core."""

import pytest

from dash_cockpit.shell.regions import REGIONS, as_regions, in_region


def test_regions_place_groups_by_node_id_and_only_known_regions():
    state = {
        "v": 1,
        "nodes": [
            {"id": "q-1", "backend": "b", "group": "question", "values": {}},
            {"id": "s-1", "backend": "b", "group": "slice", "values": {}},
            {"id": "q-2", "backend": "b", "view": "net", "parent": "q-1", "values": {}},
        ],
    }
    assert REGIONS == ("left",)
    found = as_regions({"s-1": "left", "q-1": "left"}, state)
    # the order given, not the state's
    assert in_region(found, "left") == ["s-1", "q-1"] and in_region(found, "top") == []
    assert as_regions(None, state) == {}
    for bad, message in (
        ({"x-1": "left"}, "no node 'x-1'"),
        ({"q-2": "left"}, "is a tile"),
        ({"q-1": "right"}, "region 'right'"),
        (["q-1"], "mapping"),
    ):
        with pytest.raises(ValueError, match=message):
            as_regions(bad, state)
