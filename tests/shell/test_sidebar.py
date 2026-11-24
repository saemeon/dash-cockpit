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
