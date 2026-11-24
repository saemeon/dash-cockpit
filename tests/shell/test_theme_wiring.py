"""Light and dark: the header's choice into Mantine, every view's ``context["theme"]``, the kit's figures in a dark template; headless light."""

import json

from shell_helpers import Browser, ids_in, to_json

import dash_cockpit
from dash_cockpit.core.backend import as_backend, check_backend
from dash_cockpit.core.state import run_node
from dash_cockpit.core.theme import PALETTES, theme
from dash_cockpit.kit.renderers import dark, render
from dash_cockpit.shell import style


def _context(values, context):
    figure = {
        "kind": "figure",
        "id": "f",
        "data": {
            "data": [],
            "layout": {"template": {"layout": {"paper_bgcolor": "white"}}},
        },
    }
    return [{"kind": "text", "data": json.dumps(context["theme"])}, figure]


BACKEND = {
    "id": "c",
    "title": "C",
    "groups": {"g": {"label": "G"}},
    "views": {
        "a": {"label": "A", "run": _context},
        "b": {"label": "B", "run": _context},
    },
}


def _theme(body: list) -> object:
    return json.loads(body[0]["props"]["children"][0]["props"]["children"])


def _figure(body: list) -> dict:
    return body[1]["props"]["children"][0]["props"]["figure"]


def test_a_switch_reruns_every_tile_in_the_scheme():
    app = dash_cockpit.build(BACKEND, title="T")
    layout = json.dumps(to_json(app.layout))
    assert (
        "ck-scheme-choice" in layout
        and "ck-provider" in layout
        and '"storage_type":' in layout
    )
    assert "--Dash-Fill-Inverse-Strong" in app.index_string
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    held = {
        i["node"]: None
        for i in ids_in(browser.page(state)["ck-main"]["children"], "resolved")
    }
    light = browser.router(state, held, theme="light")
    assert {n: d["theme"] for n, d in light.items()} == {"c-2": "light", "c-3": "light"}
    body = browser.tile(state, "c-2", light["c-2"])
    assert _theme(body) == theme("light") and _figure(body)["layout"]["template"] == {
        "layout": {"paper_bgcolor": "white"}
    }
    dark_ = browser.router(
        state, {**held, **light}, theme="dark", changed="ck-theme.data"
    )
    assert set(dark_) == {"c-2", "c-3"}
    body = browser.tile(state, "c-2", dark_["c-2"])
    assert _theme(body) == {"scheme": "dark", "palette": PALETTES["dark"]}
    layout = _figure(body)["layout"]
    assert (
        layout["template"]["layout"]["paper_bgcolor"] == "rgb(17,17,17)"
        and layout["paper_bgcolor"] == "rgba(0,0,0,0)"
    )
    # no choice yet: light, the same hash as before the switch existed
    assert browser.router(state, held, theme=None)["c-3"] == light["c-3"]


def test_the_dark_template_respects_a_figures_own():
    own = {
        "kind": "figure",
        "data": {"layout": {"template": "plotly_dark", "paper_bgcolor": "red"}},
    }
    assert dark(own) is own
    plain = dark(
        {"kind": "figure", "data": {"data": [], "layout": {"paper_bgcolor": "navy"}}}
    )
    assert (
        plain["data"]["layout"]["paper_bgcolor"] == "navy"
        and plain["data"]["layout"]["plot_bgcolor"] == "rgba(0,0,0,0)"
    )
    # a project's figure renderer gets the element as it is
    seen = []
    renderers = {"figure": lambda element, id_: seen.append(element) or "x"}
    render(
        {"kind": "figure", "data": {"layout": {}}},
        "n",
        0,
        renderers=renderers,
        theme="dark",
    )
    assert seen == [{"kind": "figure", "data": {"layout": {}}}]
    assert "var(--mantine-color-dimmed" in json.dumps(
        to_json(render({"kind": "note", "data": "n"}, "n", 0))
    )
    assert ".ck-band" in style.STYLE


def test_headless_and_checks_are_light():
    backends = {"c": as_backend(BACKEND)}
    state = {
        "v": 1,
        "nodes": [{"id": "c-1", "backend": "c", "view": "a", "values": {}}],
    }
    assert json.loads(run_node(state, "c-1", backends)[0]["data"])["scheme"] == "light"
    assert (
        json.loads(run_node(state, "c-1", backends, theme="dark")[0]["data"])["scheme"]
        == "dark"
    )

    def needs(values, context):
        return [{"kind": "text", "data": context["theme"]["palette"]["text"]}]

    assert check_backend(as_backend({"id": "x", "views": {"v": {"run": needs}}})) == []
