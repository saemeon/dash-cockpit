"""Layout templates in the app: the page places tiles by area, the drawer chooses the template, the choice is kept in links."""

import json
import urllib.parse

from shell_helpers import Browser, applied, dispatch, ids_in, item, key_of

import dash_cockpit
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell import page


def _run(values, context):
    return [{"kind": "text", "data": "x"}]


BACKEND = {
    "id": "t",
    "title": "T",
    "groups": {
        "g": {
            "label": "G",
            "layouts": {
                "wide": ["head head", "left right"],
                "stack": ["head", "right", "left"],
            },
        }
    },
    "views": {
        "head": {"label": "H", "run": _run},
        "left": {"label": "L", "run": _run},
        "right": {"label": "R", "run": _run},
        "extra": {"label": "E", "run": _run},
    },
}


def _templates(tree: object) -> list[dict]:
    found = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", node)
            if props.get("className") == "ck-template":
                found.append(props)
            for value in props.values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(tree)
    return found


def _areas(template: dict) -> list[tuple[str, str]]:
    return [
        (c["props"]["id"]["node"], c["props"]["style"]["--ck-area"])
        for c in template["children"]
    ]


def test_the_page_places_tiles_by_area_and_the_rest_in_a_grid():
    app = dash_cockpit.build(BACKEND, title="T")
    assert (
        ".ck-template" in app.index_string
        and page.TEMPLATE_BREAKPOINT in app.index_string
    )
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    main = browser.page(state)["ck-main"]["children"]
    (template,) = _templates(main)
    assert template["style"] == {
        "--ck-areas": '"head head" "left right"',
        "--ck-columns": "repeat(2, minmax(0, 1fr))",
    }
    # in the order of the areas: one column below the breakpoint
    assert _areas(template) == [("t-2", "head"), ("t-3", "left"), ("t-4", "right")]
    # a tile of no area: after, in the grid of spans
    assert [i["node"] for i in ids_in(main, "tile")] == ["t-2", "t-3", "t-4", "t-5"]
    assert "ck-span-1" in json.dumps(main) and "ck-grid" in json.dumps(main)


def test_the_drawer_chooses_the_template_the_page_redraws_and_a_link_keeps_it():
    app = dash_cockpit.build(BACKEND, title="T")
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    drawn = browser.page(state)["ck-drawn"]["data"]
    body = browser.settings(state, "t-1")
    (choice,) = ids_in(body["ck-drawer-body"]["children"], "layout")
    assert choice == cid("t-1", "layout")
    layout_key = browser.by_input("layout")
    pid = json.dumps(choice, sort_keys=True, separators=(",", ":"))
    response = dispatch(
        app,
        layout_key,
        [[item(choice, "value", "stack")]],
        [item("ck-state", "data", state)],
        item("ck-state", "data", out=True),
        [pid + ".value"],
    )
    chosen = applied(state, response["ck-state"]["data"])
    assert chosen["nodes"][0]["layout"] == "stack"
    # an unknown name changes nothing
    assert (
        dispatch(
            app,
            layout_key,
            [[item(choice, "value", "gone")]],
            [item("ck-state", "data", state)],
            item("ck-state", "data", out=True),
            [pid + ".value"],
        )
        == {}
    )
    redrawn = browser.page(chosen, "/", drawn)
    (template,) = _templates(redrawn["ck-main"]["children"])
    assert _areas(template) == [("t-2", "head"), ("t-4", "right"), ("t-3", "left")]
    # the link keeps the choice
    copy = key_of(app, "ck-copy.content")
    states = [
        item("ck-state", "data", chosen),
        item("ck-url", "pathname", "/t-1"),
        item("ck-url", "href", "http://x/t-1"),
        item("ck-sparse", "checked", False),
    ]
    outs = [
        item("ck-copy", "content", out=True),
        item("ck-link", "href", out=True),
        item("ck-notes", "children", out=True),
    ]
    url = dispatch(
        app, copy, [item("ck-copy", "n_clicks", 1)], states, outs, ["ck-copy.n_clicks"]
    )["ck-copy"]["content"]
    hydrated = browser.hydrate("?" + urllib.parse.urlsplit(url).query)["ck-state"][
        "data"
    ]
    assert hydrated["nodes"][0]["layout"] == "stack"


def test_a_page_offers_its_layouts_in_the_sidebar():
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    state = browser.hydrate("")["ck-state"]["data"]
    assert ids_in(browser.page(state)["ck-navbar"]["children"], "layout") == [
        cid("t-1", "layout")
    ]
