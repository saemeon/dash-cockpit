"""The regions top, bottom and right: a band above the page, a collapsible bottom panel with its header icon, and the aside shared with the docked settings."""

import json

from shell_helpers import Browser, dispatch, ids_in, item, to_json

import dash_cockpit
from dash_cockpit.shell import panels, style
from dash_cockpit.shell.panels import PANEL, aside, aside_regions, is_open


def _run(values, context):
    return [{"kind": "text", "data": context["node"]}]


def _number(key: str) -> dict:
    return {"key": key, "label": key.upper(), "kind": "number", "default": 1}


BACKEND = {
    "id": "b",
    "title": "B",
    "groups": {
        g: {"label": g.title(), "controls": [_number(k)]}
        for g, k in (("left", "l"), ("top", "t"), ("bottom", "u"), ("right", "r"))
    },
    "views": {"v": {"label": "V", "run": _run}},
}
# a group per region, each with a tile; the page places them all
START = {
    "v": 1,
    "nodes": [
        n
        for i, g in enumerate(("left", "top", "bottom", "right"), start=1)
        for n in (
            {"id": f"g-{i}", "backend": "b", "group": g, "values": {}},
            {
                "id": f"t-{i}",
                "backend": "b",
                "view": "v",
                "parent": f"g-{i}",
                "values": {},
            },
        )
    ],
}
PAGES = [
    {
        "id": "one",
        "label": "One",
        "template": ["a b c d"],
        "place": {"t-1": "a", "t-2": "b", "t-3": "c", "t-4": "d"},
    }
]
REGIONS = {"g-1": "left", "g-2": "top", "g-3": "bottom", "g-4": "right"}


def _controls(tree: object) -> list[tuple[str, str]]:
    return [(i["node"], i["key"]) for i in ids_in(tree, "control")]


def _by_input(app, input_id: str) -> str:
    (key,) = [
        k
        for k, v in app.callback_map.items()
        if [i["id"] for i in v["inputs"]] == [input_id]
    ]
    return key


def _find(app, component_id: str) -> dict | None:
    """Return a component of the layout by id (its JSON), else None."""
    found = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", {})
            if props.get("id") == component_id:
                found.append(node)
            for value in props.values():
                walk(value)

    walk(to_json(app.layout))
    return found[0] if found else None


def _app(**kwargs):
    return dash_cockpit.build(
        BACKEND, title="T", start=START, pages=PAGES, regions=REGIONS, **kwargs
    )


def test_each_region_draws_its_groups_on_every_page_and_not_among_the_page_groups():
    app = _app()
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    drawn = browser.page(state, "/one")
    assert _controls(drawn["ck-navbar"]["children"]) == [("g-1", "l")]
    assert _controls(drawn["ck-top"]["children"]) == [("g-2", "t")]
    assert _controls(drawn["ck-bottom"]["children"]) == [("g-3", "u")]
    assert _controls(drawn["ck-right"]["children"]) == [("g-4", "r")]
    assert drawn["ck-drawn"]["data"][1][:4] == ["g-1", "g-2", "g-3", "g-4"]
    # the top and bottom groups lie in a row
    assert "ck-region-row" in json.dumps(drawn["ck-top"]["children"])
    # their settings would draw their controls twice: they do not open
    for node in ("g-1", "g-2", "g-3", "g-4"):
        assert browser.settings(state, node) == {}
    assert browser.settings(state, "t-2")["ck-drawer"]["opened"] is True


def test_an_app_without_these_regions_draws_none_of_their_parts():
    app = dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES)
    for part in ("ck-top", "ck-bottom", "ck-right", "ck-toggle-bottom", "ck-panel"):
        assert _find(app, part) is None, part
    key = next(k for k in app.callback_map if "ck-main.children" in k)
    assert "ck-top" not in key and "ck-appshell.footer" not in json.dumps(
        list(app.callback_map)
    )


def test_the_bottom_panel_has_a_header_icon_and_its_state_stays_in_the_browser():
    app = _app()
    footer = next(
        c
        for c in to_json(app.layout)["props"]["children"]
        if c.get("props", {}).get("id") == "ck-appshell"
    )["props"]["footer"]
    assert footer == {"height": panels.BOTTOM_HEIGHT, "collapsed": False}
    assert _find(app, "ck-toggle-bottom") is not None
    assert ".ck-ico-bottom.ck-on" in style.ICONS
    assert _find(app, "ck-panel")["props"]["storage_type"] == "local"
    (key,) = [k for k in app.callback_map if "ck-appshell.footer" in k]
    spec = app.callback_map[key]
    assert {i["id"] for i in spec["inputs"]} == {"ck-toggle-bottom", "ck-panel"}
    assert "ck-ico-bottom.className" in key and "ck-panel.data" in key
    # the app starts it collapsed: the footer and the browser's default follow
    shut = _app(collapsed=["bottom"])
    footer = next(
        c
        for c in to_json(shut.layout)["props"]["children"]
        if c.get("props", {}).get("id") == "ck-appshell"
    )["props"]["footer"]
    assert footer["collapsed"] is True
    assert "let open = false" in json.dumps(shut._inline_scripts)
    assert "let open = true" in json.dumps(app._inline_scripts)


def test_collapsed_left_starts_the_sidebar_as_a_rail():
    app = _app(collapsed=["left"])
    shell = next(
        c
        for c in to_json(app.layout)["props"]["children"]
        if c.get("props", {}).get("id") == "ck-appshell"
    )
    assert shell["props"]["navbar"]["width"] == dash_cockpit.shell.nav.NAVBAR_RAIL
    assert "desktop: false" in json.dumps(app._inline_scripts)


def test_the_right_groups_share_the_aside_with_the_docked_settings():
    app = _app()
    shell = next(
        c
        for c in to_json(app.layout)["props"]["children"]
        if c.get("props", {}).get("id") == "ck-appshell"
    )
    # open on a large window from the start, hidden on a small one
    assert shell["props"]["aside"] == aside_regions(True)
    assert aside_regions(False)["width"] == panels.RAIL_WIDTH
    assert aside_regions(True)["collapsed"] == {"mobile": True, "desktop": False}
    assert _find(app, "ck-aside-panel")["props"]["style"] == panels.HIDDEN
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    outputs = [item(i, p, out=True) for i, p in PANEL]
    # docked settings: in the aside, under the right groups
    docked = browser.settings(state, "t-2", place="docked")
    assert docked["ck-appshell"]["aside"] == aside(True)
    assert docked["ck-aside-panel"]["style"] == panels.SHOWN
    # their close button closes the settings only: the aside stays for the groups
    closed = dispatch(
        app, _by_input(app, "ck-aside-close"), [item("ck-aside-close", "n_clicks", 1)],
        [], outputs, ["ck-aside-close.n_clicks"],
    )  # fmt: skip
    assert closed["ck-appshell"]["aside"] == aside_regions(True)
    assert closed["ck-aside-panel"]["style"] == panels.HIDDEN
    assert closed["ck-aside-rail"]["style"] == panels.HIDDEN
    # settings in the drawer: the aside keeps the groups, its settings panel hidden
    drawer = browser.settings(state, "t-2", place="drawer")
    assert drawer["ck-drawer"]["opened"] is True
    assert "ck-appshell" not in drawer
    assert drawer["ck-aside-panel"]["style"] == panels.HIDDEN
    # the settings show only while their panel shows in a wide aside
    assert is_open(False, aside(True), panels.SHOWN)
    assert not is_open(False, aside_regions(True), panels.HIDDEN)
    # the aside folds to a rail, whose gear opens the groups again
    folded = dispatch(
        app, _by_input(app, "ck-aside-fold"), [item("ck-aside-fold", "n_clicks", 1)],
        [], outputs, ["ck-aside-fold.n_clicks"],
    )  # fmt: skip
    assert folded["ck-appshell"]["aside"] == aside(False, rail=True)
    assert folded["ck-aside-rail"]["style"] == panels.SHOWN
    key = _by_input(app, "ck-aside-open")
    again = dispatch(
        app, key, [item("ck-aside-open", "n_clicks", 1)],
        [item("ck-open", "data", None), item("ck-state", "data", state)], outputs, ["ck-aside-open.n_clicks"],
    )  # fmt: skip
    assert again["ck-appshell"]["aside"] == aside_regions(True)
    assert again["ck-aside-rail"]["style"] == panels.HIDDEN
    # the app starts the right groups folded
    shut = _app(collapsed=["right"])
    shell = next(
        c
        for c in to_json(shut.layout)["props"]["children"]
        if c.get("props", {}).get("id") == "ck-appshell"
    )
    assert shell["props"]["aside"] == aside_regions(False)
    assert _find(shut, "ck-aside-rail")["props"]["style"] == panels.SHOWN


def test_the_settings_icon_is_filled_only_while_the_settings_panel_shows():
    app = _app()
    (key,) = [k for k in app.callback_map if "ck-ico-left.className" in k]
    inputs = {(i["id"], i["property"]) for i in app.callback_map[key]["inputs"]}
    assert ("ck-aside-panel", "style") in inputs


def test_the_regions_example_draws_each_region_and_the_page_icons():
    from shell_helpers import load_example

    app = load_example("regions").app
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    drawn = browser.page(state, "/compare")
    assert {n for n, _ in _controls(drawn["ck-top"]["children"])} == {"walk-1"}
    assert {n for n, _ in _controls(drawn["ck-bottom"]["children"])} == {"walk-4"}
    assert {n for n, _ in _controls(drawn["ck-right"]["children"])} == {"walk-7"}
    assert _controls(drawn["ck-navbar"]["children"]) == []
    assert "⚖" in json.dumps(drawn["ck-nav-rail"]["children"], ensure_ascii=False)
