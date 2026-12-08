"""The collapsible sidebar: a burger on small windows, a layout icon on large ones (like VS Code), the state kept per browser, drawn on the AppShell clientside."""

import json
import shutil
import subprocess

import pytest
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
    # open on a large window: the rail and the panel beside it
    assert nav.NAVBAR_WIDTH == nav.NAVBAR_RAIL + nav.NAVBAR_PANEL == 336
    assert nav.navbar() == {
        "width": 336,
        "breakpoint": "sm",
        "collapsed": {"mobile": True, "desktop": False},
    }
    # folded on a large window: the rail of page icons alone, never hidden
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
        "ck-navbar",
    }
    assert "ck-sidebar.data" in key and "ck-toggle-left.style" in key
    # the store is local: never in the state, links or presets
    store = next(
        c
        for c in to_json(app.layout)["props"]["children"]
        if c.get("props", {}).get("id") == "ck-sidebar"
    )
    assert store["props"]["storage_type"] == "local"


def _js(function: str, args: list, trigger: dict | None = None) -> object:
    """Run a clientside callback's function in Node with ``args``; ``trigger``: the triggered input (``prop_id``, ``value``). ``no_update`` comes back as "NU"."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed: the clientside functions are not run")
    script = (
        "const window = {dash_clientside: {no_update: 'NU', callback_context: "
        f"{{triggered: {json.dumps([trigger] if trigger else [])}}}}}}};\n"
        f"const f = ({function});\n"
        f"console.log(JSON.stringify(f(...{json.dumps(args)})));"
    )
    done = subprocess.run(
        [node, "-e", script], capture_output=True, text=True, check=True
    )
    return json.loads(done.stdout)


def _function(app, output: str) -> str:
    """Return the JS function of the clientside callback whose outputs name ``output``."""
    (spec,) = [c for c in app._callback_list if output in c["output"]]
    name = spec["clientside_function"]["function_name"]
    (script,) = [s for s in app._inline_scripts if f'ns["{name}"]' in s]
    body = script[script.index("function", script.index(f'ns["{name}"]')) :]
    return body[: body.rindex("}", 0, body.rindex("}")) + 1]


WIDE = {
    "width": 336,
    "breakpoint": "sm",
    "collapsed": {"mobile": True, "desktop": False},
}
RAIL = {**WIDE, "width": 56}


def test_the_rail_stays_and_the_panel_opens_beside_it():
    app = dash_cockpit.build(BACKEND, title="T")
    sidebar = _function(app, "ck-appshell.navbar")
    controls = [{"type": "Text"}]
    # on load: open (no stored choice), the layout icon shows
    assert _js(sidebar, [False, 0, None, controls]) == ["NU", False, WIDE, {}]
    # the stored choice wins: folded is the rail alone
    stored = {"mobile": False, "desktop": False}
    assert _js(sidebar, [False, 0, stored, controls]) == ["NU", False, RAIL, {}]
    # the layout icon toggles and stores
    click = {"prop_id": "ck-toggle-left.n_clicks", "value": 1}
    assert _js(sidebar, [False, 1, None, controls], click) == [stored, False, RAIL, {}]
    open_ = {"mobile": False, "desktop": True}
    assert _js(sidebar, [False, 2, stored, controls], click) == [open_, False, WIDE, {}]
    # the burger opens the small window's sidebar and leaves the large one's choice
    burger = {"prop_id": "ck-burger-mobile.opened", "value": True}
    found = _js(sidebar, [True, 0, stored, controls], burger)
    assert found[0] == {"mobile": True, "desktop": False}
    assert found[2]["collapsed"] == {"mobile": False, "desktop": False}
    # build(collapsed=["left"]): folded until the viewer chose
    shut = _function(
        dash_cockpit.build(BACKEND, title="T", collapsed=["left"]),
        "ck-appshell.navbar",
    )
    assert _js(shut, [False, 0, None, controls])[2] == RAIL
    assert _js(shut, [False, 0, open_, controls])[2] == WIDE


def test_a_page_with_an_empty_panel_has_the_rail_alone_and_no_layout_icon():
    app = dash_cockpit.build(BACKEND, title="T")
    sidebar = _function(app, "ck-appshell.navbar")
    hidden = {"display": "none"}
    open_ = {"mobile": False, "desktop": True}
    # drawn empty: the rail, whatever is stored, and the stored choice is kept
    assert _js(sidebar, [False, 0, open_, []]) == ["NU", False, RAIL, hidden]
    # not drawn yet: as stored, so the first draw does not jump
    assert _js(sidebar, [False, 0, open_, None]) == ["NU", False, WIDE, {}]
    # one control (Dash sends a lone child bare) is a filled panel
    assert _js(sidebar, [False, 0, open_, {"type": "Text"}])[2] == WIDE


def test_the_current_page_icon_folds_and_unfolds_the_panel():
    app = dash_cockpit.build(BACKEND, title="T")
    (key,) = [k for k in app.callback_map if "ck-sidebar.data@" in k]
    spec = app.callback_map[key]
    assert [json.loads(i["id"]) for i in spec["inputs"]] == [
        {"type": "ck-rail", "page": ["ALL"]}
    ]
    (listed,) = [c for c in app._callback_list if "ck-sidebar.data@" in c["output"]]
    assert listed["prevent_initial_call"] is True
    rail = _function(app, "ck-sidebar.data@")
    controls = [{"type": "Text"}]
    click = {"prop_id": '{"page":"one","type":"ck-rail"}.n_clicks', "value": 1}
    folded = {"mobile": False, "desktop": False}
    open_ = {"mobile": False, "desktop": True}
    assert _js(rail, [[1], None, controls], click) == folded
    assert _js(rail, [[2], folded, controls], {**click, "value": 2}) == open_
    # a newly drawn icon (a page change) is no click
    assert _js(rail, [[0], open_, controls], {**click, "value": 0}) == "NU"
    assert _js(rail, [[], open_, controls]) == "NU"
    # nothing to fold on a page with an empty panel
    assert _js(rail, [[1], open_, []], click) == "NU"
    # build(collapsed=["left"]): the first click unfolds
    shut = _function(
        dash_cockpit.build(BACKEND, title="T", collapsed=["left"]), "ck-sidebar.data@"
    )
    assert _js(shut, [[1], None, controls], click) == open_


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
