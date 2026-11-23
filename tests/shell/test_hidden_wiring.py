"""Hidden controls in the shell: never drawn, held in the state and carried by links."""

import copy
import json
import urllib.parse

from shell_helpers import Browser, dispatch, ids_in, item, key_of

import dash_cockpit
from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.saved import decode_link
from dash_cockpit.core.state import resolve
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell import settings

FOCUS = {
    "key": "focus",
    "label": "Focus",
    "kind": "select",
    "options": ["a", "b"],
    "hidden": True,
    "section": "Hidden",
}
MARK = {"key": "mark", "label": "Mark", "kind": "switch", "hidden": True}


def _backend(example: object) -> dict:
    group = example.BACKEND["groups"]["series"]
    line = example.BACKEND["views"]["line"]
    return {
        **example.BACKEND,
        "groups": {"series": {**group, "controls": [*group["controls"], FOCUS]}},
        "views": {
            **example.BACKEND["views"],
            "line": {**line, "controls": [*line["controls"], MARK]},
        },
    }


def test_hidden_controls_are_not_drawn(example):
    backend = _backend(example)
    app = dash_cockpit.build(backend, title="T")
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    navbar = browser.page(state)["ck-navbar"]["children"]
    assert [i["key"] for i in ids_in(navbar, "box")] == [
        "seed",
        "months",
        "trend",
        "noise",
        "reset",
    ]
    # a section of hidden controls only is not drawn
    assert ids_in(navbar, "section") == []
    tile = next(n["id"] for n in state["nodes"] if n.get("view") == "line")
    drawer = settings.body(state, tile, {"walk": as_backend(backend)})
    assert [i["key"] for i in ids_in(drawer, "box")] == ["log"]
    assert [i["key"] for i in ids_in(drawer, "own")] == [
        "seed",
        "months",
        "trend",
        "noise",
    ]
    # held in force all the same
    assert resolve(state, tile, {"walk": as_backend(backend)})[0]["focus"] == "a"


def test_a_link_round_trips_a_hidden_value(example):
    backend = _backend(example)
    app = dash_cockpit.build(backend, title="T")
    browser = Browser(app)
    state = copy.deepcopy(browser.hydrate("")["ck-state"]["data"])
    state["nodes"][0]["values"]["focus"] = "b"
    tile = next(n["id"] for n in state["nodes"] if n.get("view") == "line")
    state["nodes"][[n["id"] for n in state["nodes"]].index(tile)]["values"]["mark"] = (
        True
    )
    key = key_of(app, "..ck-copy.content")
    for follow in (False, True):
        inputs = [item("ck-copy", "n_clicks", 1)]
        states = [
            item("ck-state", "data", state),
            item("ck-url", "pathname", "/"),
            item("ck-url", "href", "http://localhost:8050/"),
            item("ck-sparse", "checked", follow),
        ]
        outputs = [
            item("ck-copy", "content", out=True),
            item("ck-link", "href", out=True),
            item("ck-notes", "children", out=True),
        ]
        url = dispatch(app, key, inputs, states, outputs, ["ck-copy.n_clicks"])[
            "ck-copy"
        ]["content"]
        search = "?" + urllib.parse.urlsplit(url).query
        found = Browser(app).hydrate(search)["ck-state"]["data"]
        values = resolve(found, tile, {"walk": as_backend(backend)})[0]
        assert values["focus"] == "b" and values["mark"] is True
        assert decode_link(search)[2] == []


def test_the_sections_of_hidden_controls_stay_unshown(example):
    backend = _backend(example)
    group = backend["groups"]["series"]
    controls = [
        {**c, "section": "Shape"} if c["key"] in ("noise", "focus") else c
        for c in group["controls"]
    ]
    controls[-1] = {**controls[-1], "when": ["seed", [1]]}
    controls[3] = {**controls[3], "when": ["seed", [5]]}
    backend = {**backend, "groups": {"series": {**group, "controls": controls}}}
    app = dash_cockpit.build(backend, title="T")
    state = Browser(app).hydrate("")["ck-state"]["data"]
    # Shape holds noise (shown while seed is 5) and the hidden focus (its when holds): hidden
    key = key_of(app, '"role":"section"')
    ids = [cid("walk-1", "section", "Shape")]
    response = dispatch(
        app,
        key,
        [item("ck-state", "data", state)],
        [[item(i, "style", None) for i in ids]],
        [item(i, "style", out=True) for i in ids],
        ["ck-state.data"],
    )
    assert {json.loads(k)["key"]: v["style"] for k, v in response.items()} == {
        "Shape": {"display": "none"}
    }
