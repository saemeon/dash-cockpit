"""The collapsible sidebar: a burger on small windows, a layout icon on large ones (like VS Code), the state kept per browser, drawn on the AppShell clientside."""

import json

from shell_helpers import to_json

import dash_cockpit
from dash_cockpit.shell import nav

BACKEND = {
    "id": "s",
    "title": "S",
    "views": {"v": {"label": "V", "run": lambda values, context: []}},
}


def test_the_burger_and_the_layout_icon_collapse_the_navbar_clientside_and_the_state_stays_in_the_browser():
    app = dash_cockpit.build(BACKEND, title="T")
    layout = json.dumps(to_json(app.layout))
    for name in ("ck-burger-mobile", "ck-toggle-left", "ck-appshell", "ck-sidebar"):
        assert f'"{name}"' in layout
    assert nav.navbar() == {
        "width": 280,
        "breakpoint": "sm",
        "collapsed": {"mobile": True, "desktop": False},
    }
    # closed on a large window: a rail of page icons, never hidden
    assert nav.navbar(mobile=True, desktop=False)["collapsed"] == {
        "mobile": False,
        "desktop": False,
    }
    (key,) = [k for k in app.callback_map if "ck-appshell.navbar" in k]
    spec = app.callback_map[key]
    assert {i["id"] for i in spec["inputs"]} == {
        "ck-burger-mobile",
        "ck-toggle-left",
        "ck-sidebar",
    }
    assert "ck-sidebar.data" in key
    # the store is local: never in the state, links or presets
    store = next(
        c
        for c in to_json(app.layout)["props"]["children"]
        if c.get("props", {}).get("id") == "ck-sidebar"
    )
    assert store["props"]["storage_type"] == "local"


def test_the_layout_icons_show_whether_each_side_is_open():
    app = dash_cockpit.build(BACKEND, title="T")
    layout = json.dumps(to_json(app.layout))
    for name in ("ck-toggle-left", "ck-toggle-right", "ck-ico-left", "ck-ico-right"):
        assert f'"{name}"' in layout
    (key,) = [k for k in app.callback_map if "ck-ico-left.className" in k]
    spec = app.callback_map[key]
    assert {(i["id"], i["property"]) for i in spec["inputs"]} == {
        ("ck-appshell", "navbar"),
        ("ck-appshell", "aside"),
        ("ck-drawer", "opened"),
        ("ck-aside-panel", "style"),
    }


def _ids(node) -> set[str]:
    """Collect the ids of a serialised layout node and its children."""
    found: set[str] = set()
    if isinstance(node, dict):
        props = node.get("props", {})
        if isinstance(props.get("id"), str):
            found.add(props["id"])
        found |= _ids(props.get("children"))
    elif isinstance(node, list):
        for child in node:
            found |= _ids(child)
    return found


def test_each_layout_icon_sits_on_the_side_of_its_panel():
    app = dash_cockpit.build(BACKEND, title="T")
    shell = next(
        c
        for c in to_json(app.layout)["props"]["children"]
        if c.get("props", {}).get("id") == "ck-appshell"
    )
    header = next(
        c for c in shell["props"]["children"] if c["type"] == "AppShellHeader"
    )
    start, end = header["props"]["children"]["props"]["children"]
    assert "ck-toggle-left" in _ids(start)
    assert "ck-toggle-right" in _ids(end)
    assert "ck-toggle-left" not in _ids(end)


def test_a_landing_goes_to_its_page_and_tile_clientside():
    app = dash_cockpit.build(BACKEND, title="T")
    layout = json.dumps(to_json(app.layout))
    assert '"ck-landing"' in layout
    (key,) = [
        k
        for k in app.callback_map
        if "ck-url.pathname" in k and "ck-landing" in str(app.callback_map[k]["inputs"])
    ]
    assert [i["id"] for i in app.callback_map[key]["inputs"]] == ["ck-landing"]
