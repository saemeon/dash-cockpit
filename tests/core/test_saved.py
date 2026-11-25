"""Saved formats: pinned and sparse links, presets, recipes; golden fixtures of v1; the limits of the reader."""

import base64
import json
import random
import zlib
from pathlib import Path

import pytest

from dash_cockpit.core import saved
from dash_cockpit.core.state import resolve

GOLDEN = Path(__file__).parent / "golden"


def _token(obj: object) -> str:
    return "?s=" + base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip(
        "="
    )


def test_golden_link_v1(state, backends):
    token = (GOLDEN / "link_v1.txt").read_text().strip()
    expected = json.loads((GOLDEN / "link_v1.json").read_text())
    found, page, notes = saved.decode_link("?s=" + token)
    assert (
        notes == []
        and page == "walk-1"
        and found == {"v": 1, "nodes": expected["nodes"]}
    )
    # the writer still writes the same plain token for the same state
    assert saved.encode_token(expected, compress=False) == token
    # a compressed token of the same link reads the same
    packed = (GOLDEN / "link_v1_z.txt").read_text().strip()
    assert packed.startswith("z.") and saved.decode_link("?s=" + packed) == (
        found,
        page,
        [],
    )
    # the writer writes the shorter: here the compressed; the loose tile walk-5 also
    # pins the group keys it reads at their defaults (D8)
    query = saved.encode_link(state, backends, page="walk-1")
    pinned = json.loads(json.dumps(found))
    pinned["nodes"][4]["values"] = {"months": 60, "noise": 1.0, "seed": 1, "trend": 0.2}
    assert (
        query.startswith("?s=z.")
        and len(query) < len(token)
        and saved.decode_link(query) == (pinned, page, [])
    )


def test_compressed_tokens_are_read_with_limits():
    small = {"v": 1, "nodes": []}
    assert saved.encode_token(small) == saved.encode_token(
        small, compress=False
    )  # plain is shorter
    bomb = (
        "z."
        + base64.urlsafe_b64encode(
            zlib.compress(b" " * (saved.MAX_JSON + 1), 9)
        ).decode()
    )
    assert len(bomb) < 2_000 and saved.decode_token(bomb) == (
        None,
        [f"link too large (over {saved.MAX_JSON} bytes unpacked)"],
    )
    cut = saved.encode_token({"v": 1, "nodes": [], "pad": "x" * 500}, compress=True)[
        :-8
    ]
    for token in (
        "z.",
        "z.@@@",
        "z." + base64.urlsafe_b64encode(b"not zlib").decode(),
        cut,
    ):
        assert saved.decode_token(token) == (None, ["link could not be read"]), token
    rng = random.Random(0)
    huge = {
        "v": 1,
        "nodes": [
            {
                "id": "gone-1",
                "backend": "gone",
                "view": "x",
                "values": {
                    "pad": [format(rng.getrandbits(64), "x") for _ in range(3_000)]
                },
            }
        ],
    }
    query = saved.encode_link(huge, {})
    assert saved.too_long(query) is not None and saved.decode_link(query)[0] is None
    assert saved.too_long("?s=" + saved.encode_token(small)) is None


def test_golden_preset_and_recipe_v1(state):
    preset, notes = saved.read_preset(
        json.loads((GOLDEN / "preset_v1.json").read_text())
    )
    assert notes == [] and preset == {
        "group": "team",
        "name": "Seed one and two",
        "state": state,
    }
    recipe, notes = saved.read_recipe(
        json.loads((GOLDEN / "recipe_v1.json").read_text())
    )
    assert (
        notes == []
        and recipe["order"] == ["walk-2", "walk-4"]
        and recipe["state"] == state
    )
    assert (
        recipe["title"] == "Monthly note"
        and recipe["created"] == "2026-11-13T10:00:00Z"
    )


def test_pinned_writes_full_values_and_keeps_inheritance(backends):
    start = {"v": 1, "nodes": [
        {"id": "walk-1", "backend": "walk", "group": "series", "values": {}},
        {"id": "walk-2", "backend": "walk", "group": "series", "parent": "walk-1", "values": {"seed": 5}},
        {"id": "walk-3", "backend": "walk", "view": "line", "parent": "walk-2", "values": {"months": 24, "colour": "red"}},
    ]}  # fmt: skip
    pinned = saved.pin(start, backends)["nodes"]
    assert (
        pinned[0]["values"] == {"seed": 1, "months": 60, "trend": 0.2, "noise": 1.0}
        and pinned[0]["v"] == 1
    )
    assert pinned[1]["values"] == {"seed": 5}
    # the tile's own key, its override of an inherited key ("Own"), an unknown key kept
    assert pinned[2]["values"] == {"log": False, "months": 24, "colour": "red"}
    for node_id in ("walk-2", "walk-3"):
        assert (
            resolve(saved.pin(start, backends), node_id, backends)[0]
            == resolve(start, node_id, backends)[0]
        )


def test_sparse_keeps_only_differences(state, backends):
    state["nodes"][0]["values"]["noise"] = 2.0
    nodes = saved.sparse(state, backends)["nodes"]
    assert (
        nodes[0]["values"] == {"noise": 2.0}
        and nodes[1]["values"] == {}
        and nodes[2]["values"] == {"seed": 2}
    )
    query = saved.encode_link(state, backends, follow_defaults=True)
    found, page, _ = saved.decode_link(query)
    assert page is None
    for node in ("walk-2", "walk-4", "walk-5"):
        assert resolve(found, node, backends)[0] == resolve(state, node, backends)[0]


def test_unknown_backend_values_travel_unchanged(backends):
    state = {
        "v": 1,
        "nodes": [
            {"id": "gone-1", "backend": "gone", "view": "x", "values": {"a": [1, 2]}}
        ],
    }
    assert saved.decode_link(saved.encode_link(state, backends))[0] == state


@pytest.mark.parametrize(
    "search",
    [
        "",
        "?s=",
        "?s=@@@",
        "?s=" + "A" * 20_000,
        _token("not a state"),
        _token({"v": 2, "nodes": []}),
        "?s=" + base64.urlsafe_b64encode(b"[" * 10_000).decode(),
        "?s=" + base64.urlsafe_b64encode(b"\xff\xfe").decode(),
    ],
)
def test_unreadable_links_give_none(search):
    found, page, notes = saved.decode_link(search)
    assert found is None and page is None
    assert (notes == []) == (search in ("", "?s="))


def test_limits_of_the_reader():
    nodes = [
        {"id": f"walk-{i}", "backend": "walk", "view": "summary", "values": {}}
        for i in range(250)
    ]
    state, notes = saved.read_state({"v": 1, "nodes": nodes})
    assert len(state["nodes"]) == saved.MAX_NODES and "first 200" in notes[0]
    raw = {"v": 1, "nodes": [
        {"id": "ok-1", "backend": "walk", "view": "line", "title": "t" * 500, "values": {"log": True, "long": "x" * 5000, "nested": [[[[[[[[1]]]]]]]], "seed": 3}},
        {"id": "ok-1", "backend": "walk", "view": "line", "values": {}},
        {"id": "../etc", "backend": "walk", "view": "line", "values": {}},
        {"id": "x", "backend": "walk;import os", "view": "line", "values": {}},
        {"id": "y", "backend": "walk", "values": {}},
        {"id": "z", "backend": "walk", "view": "a", "group": "b", "values": {}},
        "not a node",
    ], "layout": {"ok-1": [0, 0, 2, 2], "../etc": [1, 1, 1, 1], "nobody": [0, 0, 1, 1], "y": "bad"}}  # fmt: skip
    state, notes = saved.read_state(raw)
    ids = [n["id"] for n in state["nodes"]]
    assert (
        ids[0] == "ok-1"
        and len(ids) == 3
        and len(set(ids)) == 3
        and all(len(i) <= 32 for i in ids)
    )
    first = state["nodes"][0]
    assert len(first["title"]) == saved.MAX_TITLE and first["values"] == {
        "log": True,
        "seed": 3,
    }
    assert state["layout"] == {"ok-1": [0, 0, 2, 2]}
    assert len(notes) >= 6


def test_a_node_span_is_kept_in_pinned_and_sparse_links(state, backends):
    state["nodes"][1]["span"] = "full"
    state["nodes"][3]["span"] = 2
    for follow in (False, True):
        found, _, notes = saved.decode_link(
            saved.encode_link(state, backends, follow_defaults=follow)
        )
        assert notes == [] and [n.get("span") for n in found["nodes"]] == [
            None,
            "full",
            None,
            2,
            None,
        ]
    # a span that is not one of SPANS is dropped on reading
    for bad in (3, True, "wide", [2]):
        found, _ = saved.read_state(
            {"v": 1, "nodes": [{**state["nodes"][1], "span": bad}]}
        )
        assert "span" not in found["nodes"][0]


def test_a_tiles_grid_position_is_kept_in_links_and_read_tolerantly(state, backends):
    state["nodes"][1]["pos"] = [0, 0, 8, 9]
    for follow in (False, True):
        found, _, notes = saved.decode_link(
            saved.encode_link(state, backends, follow_defaults=follow)
        )
        assert notes == [] and [n.get("pos") for n in found["nodes"]] == [
            None,
            [0, 0, 8, 9],
            None,
            None,
            None,
        ]
    # anything but four integers in range is dropped; a group holds no position
    for bad in (
        [0, 0, 0, 1],
        [-1, 0, 1, 1],
        [0, 0, 1],
        [0, 0, 1, True],
        [0, 0, 1, 1.0],
        "0,0,1,1",
        [0, 0, 1, 1001],
    ):
        found, notes = saved.read_state(
            {"v": 1, "nodes": [{**state["nodes"][1], "pos": bad}]}
        )
        assert "pos" not in found["nodes"][0] and notes == [], bad
    found, _ = saved.read_state(
        {"v": 1, "nodes": [{**state["nodes"][0], "pos": [0, 0, 1, 1]}]}
    )
    assert "pos" not in found["nodes"][0]


def test_golden_preset_v1_with_a_landing(state):
    preset, notes = saved.read_preset(
        json.loads((GOLDEN / "preset_v1_landing.json").read_text())
    )
    assert notes == [] and preset == {
        "group": "team",
        "name": "Seed two, growth",
        "state": state,
        "page": "detail",
        "focus": "walk-4",
    }


def test_a_preset_names_the_page_and_tile_it_opens(state, backends):
    written = saved.write_preset(
        state, backends, group="", name="X", page="/detail/", focus="walk-4"
    )
    assert written["page"] == "detail" and written["focus"] == "walk-4"
    preset, notes = saved.read_preset(written)
    assert notes == [] and (preset["page"], preset["focus"]) == ("detail", "walk-4")
    # without them, no keys (as before)
    plain = saved.write_preset(state, backends, group="", name="X")
    assert "page" not in plain and "focus" not in saved.read_preset(plain)[0]
    # a focus that is no tile of the state, or a page that is no text: a note, dropped
    for bad in ({"focus": "walk-1"}, {"focus": "nobody"}, {"page": 3}):
        preset, notes = saved.read_preset({**plain, **bad})
        assert preset is not None and not ({"page", "focus"} & set(preset))
        assert len(notes) == 1 and notes[0].startswith("preset: ")
