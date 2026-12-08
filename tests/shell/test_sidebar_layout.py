"""The sidebar layout: the rail of page icons beside the panel of group controls, groups shown on every page, the docked settings collapsed to a rail and opened by a tile's gear."""

import json

import pytest
from shell_helpers import Browser, dispatch, ids_in, item, to_json

import dash_cockpit
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell import nav
from dash_cockpit.shell.panels import (
    ASIDE_WIDTH,
    PANEL,
    RAIL_WIDTH,
    aside,
    is_open,
)


def _run(values, context):
    return [{"kind": "text", "data": context["node"]}]


def _number(key: str) -> dict:
    return {"key": key, "label": key.upper(), "kind": "number", "default": 1}


BACKEND = {
    "id": "b",
    "title": "B",
    "groups": {
        "question": {"label": "Question", "controls": [_number("year")]},
        "slice": {"label": "Slice", "controls": [_number("depth")]},
    },
    "views": {k: {"label": k.title(), "run": _run} for k in ("net", "flow")},
}
# the question's tile is on "one" only; "two" places only the slice's tile
START = {
    "v": 1,
    "nodes": [
        {"id": "q-1", "backend": "b", "group": "question", "values": {}},
        {"id": "q-2", "backend": "b", "view": "net", "parent": "q-1", "values": {}},
        {"id": "s-1", "backend": "b", "group": "slice", "values": {}},
        {"id": "s-2", "backend": "b", "view": "flow", "parent": "s-1", "values": {}},
    ],
}
PAGES = [
    {"id": "one", "label": "One", "template": ["a"], "place": {"q-2": "a"}},
    {"id": "two", "label": "Two", "template": ["a"], "place": {"s-2": "a"}},
]


def _controls(navbar: list) -> list[tuple[str, str]]:
    return [(i["node"], i["key"]) for i in ids_in(navbar, "control")]


def _by_input(app, input_id: str) -> str:
    (key,) = [
        k
        for k, v in app.callback_map.items()
        if [i["id"] for i in v["inputs"]] == [input_id]
    ]
    return key


def _navbar_ids(app) -> list[str]:
    """Return the ids in the AppShell's navbar, in order."""
    found = []

    def walk(node: object, inside: bool) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child, inside)
        elif isinstance(node, dict):
            props = node.get("props", {})
            here = inside or node.get("type") == "AppShellNavbar"
            if here and isinstance(props.get("id"), str):
                found.append(props["id"])
            for value in props.values():
                walk(value, here)

    walk(to_json(app.layout), False)
    return found


def _hidden_from(app, component_id: str) -> str | None:
    """Return the window size from which the box around a component is hidden."""
    found = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", {})
            inner = props.get("children")
            if (
                isinstance(inner, dict)
                and inner.get("props", {}).get("id") == component_id
            ):
                found.append(props.get("hiddenFrom"))
            for value in props.values():
                walk(value)

    walk(to_json(app.layout))
    (size,) = found
    return size


def test_page_links_draw_in_the_small_window_sidebar_above_the_group_controls():
    app = dash_cockpit.build(
        BACKEND, title="T", start=START, pages=PAGES, page_links="sidebar"
    )
    assert _navbar_ids(app) == ["ck-nav-rail", "ck-nav", "ck-navbar"]
    # a large window has the rail: the named links show only below it
    assert _hidden_from(app, "ck-nav") == "sm"
    state = Browser(app).hydrate("")["ck-state"]["data"]
    drawn = Browser(app).page(state, "/two")
    links = [c for c in drawn["ck-nav"]["children"] if c["type"] == "NavLink"]
    assert [(c["props"]["href"], c["props"]["active"]) for c in links] == [
        ("/one", False),
        ("/two", True),
    ]
    # the header's badges stay the default
    header = dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES)
    assert _navbar_ids(header) == ["ck-nav-rail", "ck-navbar"]
    badges = Browser(header).page(state, "/two")["ck-nav"]["children"]
    assert [b["type"] for b in badges] == ["Link", "Link"]


def test_page_links_of_top_level_groups_draw_in_the_sidebar_too():
    app = dash_cockpit.build(BACKEND, title="T", start=START, page_links="sidebar")
    state = Browser(app).hydrate("")["ck-state"]["data"]
    drawn = Browser(app).page(state, "/s-1")["ck-nav"]["children"]
    assert [
        (c["props"]["href"], c["props"]["active"])
        for c in drawn
        if c["type"] == "NavLink"
    ] == [("/q-1", False), ("/s-1", True)]


def test_a_sidebar_group_shows_on_every_page_once_and_first():
    app = dash_cockpit.build(
        BACKEND, title="T", start=START, pages=PAGES, regions={"q-1": "left"}
    )
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    # "two" places none of the question's tiles: its controls show all the same
    two = browser.page(state, "/two")
    assert _controls(two["ck-navbar"]["children"]) == [
        ("q-1", "year"),
        ("s-1", "depth"),
    ]
    assert two["ck-drawn"]["data"][1] == ["q-1", "s-1", "s-2"]
    # "one": the question's tile is there; its controls are drawn once
    one = browser.page(state, "/one")
    assert _controls(one["ck-navbar"]["children"]) == [("q-1", "year")]
    # a change of the question's year is written into its node, from any page
    changed = browser.sync(
        state, [(cid("q-1", "control", "year"), 7)], cid("q-1", "control", "year")
    )
    node = next(n for n in changed["nodes"] if n["id"] == "q-1")
    assert node["values"] == {"year": 7}


def test_a_sidebar_group_on_top_level_pages_and_its_settings_stay_in_the_sidebar():
    app = dash_cockpit.build(BACKEND, title="T", start=START, regions={"q-1": "left"})
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    assert _controls(browser.page(state, "/s-1")["ck-navbar"]["children"]) == [
        ("q-1", "year"),
        ("s-1", "depth"),
    ]
    assert _controls(browser.page(state, "/q-1")["ck-navbar"]["children"]) == [
        ("q-1", "year")
    ]
    # its settings would draw its controls a second time: they do not open
    assert browser.settings(state, "q-1") == {}
    assert browser.settings(state, "s-2")["ck-drawer"]["opened"] is True


def test_a_sidebar_group_a_link_dropped_is_named_and_bad_ones_fail_at_build():
    app = dash_cockpit.build(
        BACKEND, title="T", start=START, pages=PAGES, regions={"q-1": "left"}
    )
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    state["nodes"] = [n for n in state["nodes"] if n["id"] not in ("q-1", "q-2")]
    navbar = browser.page(state, "/two")["ck-navbar"]["children"]
    assert "Not in this state: q-1." in json.dumps(navbar)
    assert _controls(navbar) == [("s-1", "depth")]
    for bad, message in (
        ({"q-9": "left"}, "no node 'q-9'"),
        ({"q-2": "left"}, "'q-2' is a tile"),
        ({"q-1": "middle"}, "region 'middle' is not one of"),
        (["q-1"], "mapping of group node id"),
    ):
        with pytest.raises(ValueError, match=message):
            dash_cockpit.build(BACKEND, title="T", start=START, regions=bad)
    with pytest.raises(ValueError, match="page_links"):
        dash_cockpit.build(BACKEND, title="T", start=START, page_links="left")


def test_a_tile_opens_its_settings_on_its_gear():
    app = dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES)
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    main = browser.page(state, "/one")["ck-main"]["children"]
    gear = cid("q-2", "menu", "settings")
    assert gear in ids_in(main, "menu")
    text = json.dumps(main)
    # the settings button, and "Settings" first in the tile's menu (its own id)
    assert '"aria-label": "Settings"' in text
    assert cid("q-2", "menu", "open") in ids_in(main, "menu")
    docked = browser.settings(state, "q-2", place="docked")
    assert docked["ck-appshell"]["aside"] == aside(True)
    assert docked["ck-aside-panel"]["style"] == {}
    assert docked["ck-aside-rail"]["style"] == {"display": "none"}


def test_the_docked_settings_collapse_to_a_rail_that_opens_them_again():
    app = dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES)
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    assert aside(False, rail=True) == {
        "width": RAIL_WIDTH,
        "breakpoint": "sm",
        "collapsed": {"mobile": True, "desktop": False},
    }
    assert is_open(False, aside(True)) and is_open(True, aside(False))
    assert not is_open(False, aside(False, rail=True)) and not is_open(None, None)
    assert aside(True)["width"] == ASIDE_WIDTH
    outputs = [item(i, p, out=True) for i, p in PANEL]
    closed = dispatch(
        app,
        _by_input(app, "ck-aside-close"),
        [item("ck-aside-close", "n_clicks", 1)],
        [],
        outputs,
        ["ck-aside-close.n_clicks"],
    )
    assert closed["ck-appshell"]["aside"] == aside(False, rail=True)
    assert closed["ck-aside-body"]["children"] == []
    assert closed["ck-aside-rail"]["style"] == {}
    # the rail's gear: the node open last, else a hint
    key = _by_input(app, "ck-aside-open")
    states = [item("ck-open", "data", "q-2"), item("ck-state", "data", state)]
    again = dispatch(
        app,
        key,
        [item("ck-aside-open", "n_clicks", 1)],
        states,
        outputs,
        ["ck-aside-open.n_clicks"],
    )
    assert again["ck-appshell"]["aside"] == aside(True)
    assert again["ck-aside-title"]["children"] == "Net"
    assert _controls(again["ck-aside-body"]["children"]) == []
    assert ids_in(again["ck-aside-body"]["children"], "own")
    states[0] = item("ck-open", "data", None)
    hint = dispatch(
        app,
        key,
        [item("ck-aside-open", "n_clicks", 1)],
        states,
        outputs,
        ["ck-aside-open.n_clicks"],
    )
    assert "Click a tile's" in json.dumps(hint["ck-aside-body"]["children"])


def test_the_docked_choice_draws_the_rail_on_load():
    app = dash_cockpit.build(BACKEND, title="T", start=START)
    (spec,) = [
        c for c in app._callback_list if [i["id"] for i in c["inputs"]] == ["ck-place"]
    ]
    # "initial_duplicate": it runs on load although its outputs are shared
    assert spec["prevent_initial_call"] is False


def test_the_pages_example_shows_the_sidebar_layout():
    from shell_helpers import load_example

    app = load_example("pages").app
    assert _navbar_ids(app) == ["ck-nav-rail", "ck-nav", "ck-navbar"]
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    # the baseline page places none of the scenario's tiles: its controls show first
    baseline = browser.page(state, "/baseline")
    assert {n for n, _ in _controls(baseline["ck-navbar"]["children"])} == {
        "walk-1",
        "walk-5",
    }
    assert _controls(baseline["ck-navbar"]["children"])[0][0] == "walk-1"
    assert [
        c["props"]["href"]
        for c in baseline["ck-nav"]["children"]
        if c["type"] == "NavLink"
    ] == ["/overview", "/detail", "/board", "/baseline"]
    tiles = ids_in(baseline["ck-main"]["children"], "menu")
    assert cid("walk-6", "menu", "settings") in tiles


def _icon(entry: dict) -> tuple[dict, dict]:
    """Return a rail entry's tooltip and icon; another page's entry is a link around them."""
    tip = entry["props"]["children"] if entry["type"] == "Link" else entry
    return tip["props"], tip["props"]["children"]["props"]


def test_the_rail_has_an_icon_per_page_and_the_current_one_is_a_button():
    from dash_cockpit.shell.nav import NAVBAR_RAIL, initials

    # folded on a large window: the rail alone; on a small one: hidden
    assert nav.navbar(desktop=False) == {
        "width": NAVBAR_RAIL,
        "breakpoint": "sm",
        "collapsed": {"mobile": True, "desktop": False},
    }
    assert [
        initials(t) for t in ("Oil exposure", "trade", "Board", "Baseline", "  ", "- x")
    ] == ["OE", "Tr", "Bo", "Ba", "·", "X"]
    app = dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES)
    state = Browser(app).hydrate("")["ck-state"]["data"]
    icons = Browser(app).page(state, "/two")["ck-nav-rail"]["children"]
    found = [
        (
            c["type"],
            c["props"].get("href"),
            _icon(c)[0]["label"],
            _icon(c)[1]["variant"],
            _icon(c)[1].get("id"),
        )
        for c in icons
    ]
    # another page: a link; the current page: a button that folds the panel
    assert found == [
        ("Link", "/one", "One", "subtle", None),
        ("Tooltip", None, "Two", "filled", {"type": "ck-rail", "page": "two"}),
    ]
    assert _icon(icons[1])[1]["n_clicks"] == 0
    # the rail of top-level group pages
    plain = dash_cockpit.build(BACKEND, title="T", start=START)
    hrefs = [
        c["props"].get("href")
        for c in Browser(plain).page(state, "/q-1")["ck-nav-rail"]["children"]
    ]
    assert hrefs == [None, "/s-1"]


def test_the_panel_holds_the_group_controls_and_is_empty_without_any():
    # every group of the page in a region elsewhere: nothing is left for the panel
    app = dash_cockpit.build(
        BACKEND,
        title="T",
        start=START,
        pages=PAGES,
        regions={"q-1": "top", "s-1": "top"},
    )
    state = Browser(app).hydrate("")["ck-state"]["data"]
    assert Browser(app).page(state, "/one")["ck-navbar"]["children"] == []
    # a left region fills it on every page, page links or not
    left = dash_cockpit.build(
        BACKEND,
        title="T",
        start=START,
        pages=PAGES,
        page_links="sidebar",
        regions={"q-1": "left", "s-1": "top"},
    )
    drawn = Browser(left).page(state, "/two")["ck-navbar"]["children"]
    assert _controls(drawn) == [("q-1", "year")]
    assert "NavLink" not in json.dumps(drawn)


def test_the_header_layout_icon_toggles_the_settings_where_the_viewer_chose():
    app = dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES)
    state = Browser(app).hydrate("")["ck-state"]["data"]
    key = _by_input(app, "ck-toggle-right")
    outputs = [item(i, p, out=True) for i, p in PANEL]

    def click(place, drawer, docked, open_id="q-2"):
        states = [
            item("ck-place", "data", place),
            item("ck-open", "data", open_id),
            item("ck-state", "data", state),
            item("ck-drawer", "opened", drawer),
            item("ck-appshell", "aside", docked),
            item("ck-aside-panel", "style", {}),
        ]
        return dispatch(
            app,
            key,
            [item("ck-toggle-right", "n_clicks", 1)],
            states,
            outputs,
            ["ck-toggle-right.n_clicks"],
        )

    # docked: a rail opens to the node open last, an open aside collapses to the rail
    opened = click("docked", False, aside(False, rail=True))
    assert opened["ck-appshell"]["aside"] == aside(True)
    assert opened["ck-aside-title"]["children"] == "Net"
    shut = click("docked", False, aside(True))
    assert shut["ck-appshell"]["aside"] == aside(False, rail=True)
    # the drawer: opens, and closes when open
    assert click("drawer", False, aside(False))["ck-drawer"]["opened"] is True
    assert click("drawer", True, aside(False))["ck-drawer"]["opened"] is False
    # no node opened yet: the hint
    hint = click("docked", False, aside(False, rail=True), open_id=None)
    assert hint["ck-aside-title"]["children"] == "Settings"


def test_a_page_icon_stands_in_the_rail_for_its_initials():
    pages = [{**PAGES[0], "icon": "📈"}, PAGES[1]]
    app = dash_cockpit.build(BACKEND, title="T", start=START, pages=pages)
    state = Browser(app).hydrate("")["ck-state"]["data"]
    icons = Browser(app).page(state, "/two")["ck-nav-rail"]["children"]
    shown = [_icon(c)[1]["children"] for c in icons]
    assert shown == ["📈", "Tw"]
    assert nav.rail([("one", "One")], "one", {"one": "★"})[0].label == "One"
