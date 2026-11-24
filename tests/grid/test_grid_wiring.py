"""The layout grid in the shell: a page named in ``grid=`` drawn in it, a move written into the tiles' ``pos`` and kept in links, the other pages unchanged."""

import json
import sys
import urllib.parse
from pathlib import Path

import pytest

pytest.importorskip("dash_snap_grid")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))
from shell_helpers import Browser, dispatch, ids_in, item, to_json

import dash_cockpit
from dash_cockpit import grid
from dash_cockpit.core.saved import decode_link
from dash_cockpit.grid import draw

RUNS: list[str] = []


def _run(values, context):
    RUNS.append(context["node"])
    return [{"kind": "text", "data": f"{context['node']} n={values['n']}"}]


BACKEND = {
    "id": "p",
    "title": "P",
    "groups": {
        "g": {
            "label": "Scenario",
            "controls": [{"key": "n", "label": "N", "kind": "number", "default": 1}],
        }
    },
    "views": {
        k: {"label": k.title(), "run": _run} for k in ("level", "growth", "table")
    },
}
START = {
    "v": 1,
    "nodes": [
        {"id": "p-1", "backend": "p", "group": "g", "values": {}},
        {"id": "p-2", "backend": "p", "view": "level", "parent": "p-1", "values": {}},
        {"id": "p-3", "backend": "p", "view": "growth", "parent": "p-1", "values": {}},
        {"id": "p-4", "backend": "p", "view": "table", "parent": "p-1", "values": {}},
    ],
}
PAGES = [
    {
        "id": "overview",
        "label": "Overview",
        "template": ["level growth"],
        "place": {"p-2": "level", "p-3": "growth"},
    },
    {
        "id": "free",
        "label": "Free",
        "template": ["level level", "growth table"],
        "place": {"p-2": "level", "p-3": "growth", "p-4": "table"},
    },
]


def _find(tree: object, id_: str) -> dict | None:
    """Return the props of the component of an id in a layout's JSON."""
    if isinstance(tree, list):
        return next((f for f in (_find(c, id_) for c in tree) if f is not None), None)
    if isinstance(tree, dict):
        props = tree.get("props", tree)
        if props.get("id") == id_:
            return props
        return next(
            (
                f
                for f in (
                    _find(v, id_) for v in props.values() if isinstance(v, list | dict)
                )
                if f is not None
            ),
            None,
        )
    return None


def _grid(main: list) -> dict[str, list[int]] | None:
    found = _find(to_json(main), draw.GRID)
    return (
        None
        if found is None
        else {
            i["i"].removeprefix(draw.CELL): [i["x"], i["y"], i["w"], i["h"]]
            for i in found["layout"]
        }
    )


def _moved(app, layout: list[dict], drawn: dict, state: dict) -> dict | None:
    key = next(
        k
        for k, v in app.callback_map.items()
        if any(i["id"] == draw.GRID for i in v["inputs"])
    )
    states = [item(draw.DRAWN, "data", drawn), item("ck-state", "data", state)]
    response = dispatch(
        app,
        key,
        [item(draw.GRID, "layout", layout)],
        states,
        item("ck-state", "data", out=True),
        [draw.GRID + ".layout"],
    )
    return response.get("ck-state", {}).get("data")


def _items(positions: dict[str, list[int]]) -> list[dict]:
    return [
        {"i": draw.CELL + n, "x": x, "y": y, "w": w, "h": h}
        for n, (x, y, w, h) in positions.items()
    ]


def test_a_grid_page_places_its_tiles_from_its_template_and_the_others_stay():
    browser = Browser(
        dash_cockpit.build(
            BACKEND, title="T", start=START, pages=PAGES, grid=grid.plugin(["free"])
        )
    )
    state = browser.hydrate("")["ck-state"]["data"]
    free = browser.page(state, "/free")["ck-main"]["children"]
    assert _grid(free) == {
        "p-2": [0, 0, 12, 11],
        "p-3": [0, 11, 6, 11],
        "p-4": [6, 11, 6, 11],
    }
    assert [i["node"] for i in ids_in(free, "tile")] == ["p-2", "p-3", "p-4"]
    # locked until "Edit layout"
    props = _find(to_json(free), draw.GRID)
    assert props["isDraggable"] is False and props["isResizable"] is False
    assert _find(to_json(free), draw.EDIT)["checked"] is False
    overview = browser.page(state, "/overview")["ck-main"]["children"]
    assert _grid(overview) is None and "ck-template" in json.dumps(overview)


def test_a_move_is_written_into_pos_runs_nothing_and_is_kept_in_the_link():
    app = dash_cockpit.build(
        BACKEND, title="T", start=START, pages=PAGES, grid=grid.plugin(["free"])
    )
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    drawn = _grid(browser.page(state, "/free")["ck-main"]["children"])
    # the grid's first layout is the one drawn: nothing written
    assert _moved(app, _items(drawn), drawn, state) is None
    resolved = browser.router(state, dict.fromkeys(drawn))
    RUNS.clear()
    moved = {**drawn, "p-2": [0, 9, 6, 9], "p-3": [0, 0, 12, 6]}
    after = _moved(app, _items(moved), drawn, state)
    # every tile holds its place once one moved
    assert [n.get("pos") for n in after["nodes"]] == [
        None,
        [0, 9, 6, 9],
        [0, 0, 12, 6],
        [6, 11, 6, 11],
    ]
    # positions are no run input: no tile runs again, the page is not redrawn
    assert browser.router(after, resolved) == {} and RUNS == []
    assert (
        browser.page(
            after, "/free", drawn=browser.page(state, "/free")["ck-drawn"]["data"]
        )
        == {}
    )
    # the link keeps them; drawn again from it, the grid shows them
    url = browser.link(after, "/free")
    found, page, notes = decode_link("?" + urllib.parse.urlsplit(url).query)
    assert (
        page == "free"
        and notes == []
        and [n.get("pos") for n in found["nodes"]]
        == [n.get("pos") for n in after["nodes"]]
    )
    assert _grid(browser.page(found, "/free")["ck-main"]["children"]) == {
        "p-2": [0, 9, 6, 9],
        "p-3": [0, 0, 12, 6],
        "p-4": [6, 11, 6, 11],
    }


def test_a_top_level_group_as_a_grid_page():
    state = {
        **START,
        "nodes": [*START["nodes"][:3], {**START["nodes"][3], "pos": [0, 0, 12, 4]}],
    }
    browser = Browser(
        dash_cockpit.build(BACKEND, title="T", start=state, grid=grid.plugin(["p-1"]))
    )
    page = browser.page(browser.hydrate("")["ck-state"]["data"], "/p-1")["ck-main"][
        "children"
    ]
    # by span below the saved one
    assert _grid(page) == {
        "p-2": [0, 4, 4, 11],
        "p-3": [4, 4, 4, 11],
        "p-4": [0, 0, 12, 4],
    }


def test_build_refuses_a_grid_that_names_no_page():
    with pytest.raises(ValueError, match="grid: no page"):
        dash_cockpit.build(
            BACKEND, title="T", start=START, pages=PAGES, grid=grid.plugin(["nowhere"])
        )
    with pytest.raises(ValueError, match="list of page ids"):
        grid.plugin("free")
    with pytest.raises(ValueError, match="grid is a plug-in"):
        dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES, grid=["free"])


def test_without_the_plugin_a_grid_page_is_drawn_as_usual_with_a_note(monkeypatch):
    monkeypatch.setitem(sys.modules, "dash_cockpit.grid.draw", None)  # import fails
    assert not grid.available()
    app = dash_cockpit.build(
        BACKEND, title="T", start=START, pages=PAGES, grid=grid.plugin(["free"])
    )
    assert not any(
        i["id"] == draw.GRID for v in app.callback_map.values() for i in v["inputs"]
    )
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    free = browser.page(state, "/free")["ck-main"]["children"]
    text = json.dumps(free)
    assert _grid(free) is None and "ck-template" in text and grid.MISSING in text
    group = Browser(
        dash_cockpit.build(BACKEND, title="T", start=START, grid=grid.plugin(["p-1"]))
    )
    page = group.page(state, "/p-1")["ck-main"]["children"]
    assert grid.MISSING in json.dumps(page) and [
        i["node"] for i in ids_in(page, "tile")
    ] == ["p-2", "p-3", "p-4"]
