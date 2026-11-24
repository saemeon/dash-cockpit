"""A tile's height and frame: ``View.height`` and ``View.chrome``, validated in the core and drawn by the shell."""

import json

import pytest
from shell_helpers import Browser, ids_in, to_json

import dash_cockpit
from dash_cockpit.core.backend import as_backend
from dash_cockpit.shell import style, tile


def _run(values, context):
    return [{"kind": "text", "data": "42"}]


BACKEND = {
    "id": "f",
    "title": "F",
    "groups": {"g": {"label": "G"}},
    "views": {
        "usual": {"label": "Usual", "run": _run},
        "tall": {"label": "Tall", "run": _run, "height": "tall"},
        "fixed": {"label": "Fixed", "run": _run, "height": 120},
        "headline": {"label": "Headline", "run": _run, "chrome": False},
    },
}


def _tiles(main: list) -> dict[str, dict]:
    found = {}

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", node)
            id_ = props.get("id")
            if isinstance(id_, dict) and id_.get("role") == "tile":
                found[id_["node"]] = node
            for value in props.values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(to_json(main))
    return found


def test_heights_and_a_frameless_tile():
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    state = browser.hydrate("")["ck-state"]["data"]
    main = browser.page(state)["ck-main"]["children"]
    tiles = _tiles(main)
    assert (
        tiles["f-2"]["props"]["style"]["minHeight"] == "280px"
        and tiles["f-2"]["type"] == "Paper"
    )
    assert tiles["f-3"]["props"]["style"]["minHeight"] == tile.TALL
    assert tiles["f-4"]["props"]["style"]["height"] == "120px"
    bare = tiles["f-5"]
    # no frame, no title; the menu in a corner, its settings still reachable
    assert (
        bare["type"] == "Div"
        and "ck-bare" in bare["props"]["className"]
        and "ck-tile" in bare["props"]["className"]
    )
    assert bare["props"]["style"]["minHeight"] == 0
    assert "Headline" not in json.dumps(bare)
    assert [i["key"] for i in ids_in(bare, "menu")] == [
        "settings",
        "open",
        "refresh",
        "download",
        "about",
    ]
    assert bare["props"]["children"][0]["props"]["className"] == "ck-menu"
    assert ".ck-bare:hover > .ck-menu" in style.STYLE


@pytest.mark.parametrize("height", ["huge", 10, 5000, True, 1.5])
def test_a_height_out_of_range_is_refused(height):
    with pytest.raises(ValueError, match="height"):
        as_backend({"id": "b", "views": {"v": {"run": _run, "height": height}}})


def test_chrome_is_a_flag():
    with pytest.raises(ValueError, match="chrome"):
        as_backend({"id": "b", "views": {"v": {"run": _run, "chrome": "no"}}})
    view = as_backend({"id": "b", "views": {"v": {"run": _run}}}).views["v"]
    assert (view.height, view.chrome) == ("auto", True)
