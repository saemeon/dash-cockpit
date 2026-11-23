"""A tile's measured width: the store ``ck-width`` through the router into the run context, re-running a tile only across steps."""

import json

from shell_helpers import Browser, ids_in, load_example

import dash_cockpit
from dash_cockpit.core.theme import PALETTES
from dash_cockpit.shell import clientside, tile


def _context(values, context):
    return [{"kind": "text", "data": json.dumps(dict(context), sort_keys=True)}]


BACKEND = {
    "id": "w",
    "title": "Width",
    "groups": {
        "g": {
            "label": "G",
            "controls": [{"key": "n", "label": "N", "kind": "number", "default": 1}],
        }
    },
    "views": {
        "narrow": {"label": "Narrow", "run": _context},
        "wide": {"label": "Wide", "run": _context, "span": "full"},
    },
}


def _start(browser: Browser) -> tuple[dict, dict[str, dict]]:
    state = browser.hydrate("")["ck-state"]["data"]
    held = {
        i["node"]: None
        for i in ids_in(browser.page(state)["ck-main"]["children"], "resolved")
    }
    return state, browser.router(state, held)


def test_the_page_measures_its_tiles():
    app = dash_cockpit.build(BACKEND, title="T")
    assert (
        clientside.WIDTH_SCRIPT in app.index_string
        and '"ck-width"' in clientside.WIDTH_SCRIPT
    )
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    main = browser.page(state)["ck-main"]["children"]
    # each tile's frame carries its node in its id, read by the script
    assert [i["node"] for i in ids_in(main, "tile")] == ["w-2", "w-3"]
    assert "ck-width" in json.dumps(app.layout.to_plotly_json(), default=str)


def test_a_width_change_reruns_only_that_tile_and_only_across_steps():
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    state, held = _start(browser)
    assert {n: d["width_px"] for n, d in held.items()} == {"w-2": None, "w-3": None}
    first = browser.router(
        state, held, widths={"w-2": 612, "w-3": 1240}, changed="ck-width.data"
    )
    assert {n: d["width_px"] for n, d in first.items()} == {"w-2": 600, "w-3": 1250}
    held = {**held, **first}
    # within the step: nothing; across it: that tile only
    assert (
        browser.router(
            state, held, widths={"w-2": 620, "w-3": 1240}, changed="ck-width.data"
        )
        == {}
    )
    moved = browser.router(
        state, held, widths={"w-2": 680, "w-3": 1240}, changed="ck-width.data"
    )
    assert {n: d["width_px"] for n, d in moved.items()} == {"w-2": 700}
    # a width the store should not hold: not measured
    odd = browser.router(
        state, held, widths={"w-2": "wide", "w-3": -5}, changed="ck-width.data"
    )
    assert {n: d["width_px"] for n, d in odd.items()} == {"w-2": None, "w-3": None}
    # a change of values keeps the width
    changed = json.loads(json.dumps(state))
    changed["nodes"][0]["values"]["n"] = 3
    after = browser.router(changed, held, widths={"w-2": 612, "w-3": 1240})
    assert {n: d["width_px"] for n, d in after.items()} == {"w-2": 600, "w-3": 1250}


def test_the_run_context_carries_the_span_and_width():
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    state, held = _start(browser)
    widths = browser.router(state, held, widths={"w-2": 612}, changed="ck-width.data")

    def context(node: str, resolved: dict | None) -> dict:
        body = browser.tile(state, node, resolved)
        return json.loads(body[0]["props"]["children"][0]["props"]["children"])

    light = {"scheme": "light", "palette": PALETTES["light"]}
    assert context("w-2", widths["w-2"]) == {
        "node": "w-2",
        "span": 1,
        "width_px": 600,
        "theme": light,
        "reference": None,
    }
    assert context("w-3", held["w-3"]) == {
        "node": "w-3",
        "span": "full",
        "width_px": None,
        "theme": light,
        "reference": None,
    }
    # headless (no resolved store): not measured
    assert context("w-2", None)["width_px"] is None


def test_width_step():
    assert [
        tile.width_step(v)
        for v in (612, 624.9, 625, 0, 10, -1, None, True, float("nan"), "600")
    ] == [600, 600, 650, None, None, None, None, None, None, None]


def test_every_tile_is_measured_once_a_page_is_drawn():
    # a page's first widths do not hang on the resize observer alone (a template's tiles
    # got none until a resize when its first message was lost, or the page was not painted)
    app = dash_cockpit.build(
        load_example("mix").BACKEND,
        title="T",
        elements=load_example("elements").ELEMENTS,
    )
    (measure,) = [v for k, v in app.callback_map.items() if k == "ck-width.data"]
    assert [i["id"] for i in measure["inputs"]] == ["ck-drawn"]
    assert (
        "dashCockpitWidths" in app.index_string
        and "window.dashCockpitWidths = function" in app.index_string
    )
    # a tile not laid out yet (width 0) is not taken as measured
    assert "if (!(px > 0)) { return false; }" in clientside.WIDTH_SCRIPT
