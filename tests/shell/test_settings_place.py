"""A tile's settings in a drawer over the page or docked beside it (the AppShell's aside), as the viewer chose."""

import json

from shell_helpers import Browser, dispatch, ids_in, item, to_json

import dash_cockpit
from dash_cockpit.shell.callbacks import PANEL, aside


def test_settings_open_where_the_viewer_chose_and_move_when_switched(example):
    app = dash_cockpit.build(example.BACKEND, title="T")
    layout = json.dumps(to_json(app.layout))
    assert (
        '"ck-place-choice"' in layout
        and '"ck-aside-body"' in layout
        and '"storage_type": "local"' in layout
    )
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    drawer = browser.settings(state, "walk-2")
    assert (
        drawer["ck-drawer"]["opened"] is True
        and drawer["ck-aside-body"]["children"] == []
    )
    assert drawer["ck-appshell"]["aside"] == aside(False)
    docked = browser.settings(state, "walk-2", place="docked")
    assert (
        docked["ck-drawer"]["opened"] is False
        and docked["ck-drawer-body"]["children"] == []
    )
    assert docked["ck-appshell"]["aside"]["collapsed"] == {
        "mobile": False,
        "desktop": False,
    }
    assert docked["ck-aside-title"]["children"] == "Level"
    assert [
        i["key"] for i in ids_in(docked["ck-aside-body"]["children"], "control")
    ] == ["log"]
    # switched while open in the drawer: the settings move beside the page
    key = next(
        k
        for k in app.callback_map
        if k.startswith("..ck-drawer.opened") and "ck-open.data" not in k
    )
    states = [
        item("ck-open", "data", "walk-2"),
        item("ck-state", "data", state),
        item("ck-drawer", "opened", True),
        item("ck-appshell", "aside", aside(False)),
    ]
    moved = dispatch(
        app,
        key,
        [item("ck-place", "data", "docked")],
        states,
        [item(i, p, out=True) for i, p in PANEL],
        ["ck-place.data"],
    )
    assert moved["ck-drawer"]["opened"] is False and ids_in(
        moved["ck-aside-body"]["children"], "control"
    )
    # nothing open: nothing moves
    states[2] = item("ck-drawer", "opened", False)
    assert (
        dispatch(
            app,
            key,
            [item("ck-place", "data", "docked")],
            states,
            [item(i, p, out=True) for i, p in PANEL],
            ["ck-place.data"],
        )
        == {}
    )
    # closing the docked settings
    close = next(k for k in app.callback_map if k.startswith("..ck-appshell.aside"))
    outputs = [
        item("ck-appshell", "aside", out=True),
        item("ck-aside-body", "children", out=True),
        item("ck-open", "data", out=True),
    ]
    closed = dispatch(
        app,
        close,
        [item("ck-aside-close", "n_clicks", 1)],
        [],
        outputs,
        ["ck-aside-close.n_clicks"],
    )
    assert (
        closed["ck-appshell"]["aside"] == aside(False)
        and closed["ck-open"]["data"] is None
    )
