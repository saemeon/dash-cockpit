"""The colour scheme in a view's context: only views that read it get it and re-run on a switch; headless light."""

import json

import pytest
from shell_helpers import Browser, ids_in

import dash_cockpit
from dash_cockpit.core.backend import as_backend, check_backend
from dash_cockpit.core.state import run_node
from dash_cockpit.core.theme import PALETTES, theme


def _context(values, context):
    return [{"kind": "text", "data": json.dumps(context.get("theme"))}]


BACKEND = {
    "id": "c",
    "title": "C",
    "groups": {"g": {"label": "G"}},
    "views": {"plain": {"label": "Plain", "run": _context}, "themed": {"label": "Themed", "run": _context, "theme": True}},
}


def _text(body: list) -> object:
    return json.loads(body[0]["props"]["children"][0]["props"]["children"])


def test_a_switch_reruns_only_the_views_that_read_the_theme():
    app = dash_cockpit.build(BACKEND, title="T")
    layout = json.dumps(app.layout.to_plotly_json(), default=str)
    assert "ck-scheme-toggle" in layout and "ck-provider" in layout
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    held = {i["node"]: None for i in ids_in(browser.page(state)["ck-main"]["children"], "resolved")}
    light = browser.router(state, held, theme="light")
    assert "theme" not in light["c-2"] and light["c-3"]["theme"] == "light"
    assert _text(browser.tile(state, "c-2", light["c-2"])) is None
    assert _text(browser.tile(state, "c-3", light["c-3"])) == theme("light")
    dark = browser.router(state, {**held, **light}, theme="dark", changed="ck-theme.data")
    assert set(dark) == {"c-3"}
    found = _text(browser.tile(state, "c-3", dark["c-3"]))
    assert found == {"scheme": "dark", "palette": PALETTES["dark"]}
    # not chosen yet (None): light
    assert browser.router(state, held, theme=None)["c-3"]["theme"] == "light"


def test_headless_and_checks_are_light():
    backends = {"c": as_backend(BACKEND)}
    state = {"v": 1, "nodes": [{"id": "c-1", "backend": "c", "view": "themed", "values": {}}, {"id": "c-2", "backend": "c", "view": "plain", "values": {}}]}
    assert json.loads(run_node(state, "c-1", backends)[0]["data"])["scheme"] == "light"
    assert json.loads(run_node(state, "c-1", backends, theme="dark")[0]["data"])["scheme"] == "dark"
    assert run_node(state, "c-2", backends, theme="dark")[0]["data"] == "null"

    def needs(values, context):
        return [{"kind": "text", "data": context["theme"]["palette"]["text"]}]

    assert check_backend(as_backend({"id": "x", "views": {"v": {"run": needs, "theme": True}}})) == []
    with pytest.raises(ValueError, match="theme"):
        as_backend({"id": "x", "views": {"v": {"run": needs, "theme": "yes"}}})
