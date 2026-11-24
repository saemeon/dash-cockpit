"""The settings icon: a flat line icon (a CSS mask) on a tile, a band, the docked rail and in the hint; "Settings" first in a tile's menu."""

import json

from shell_helpers import Browser, dispatch, ids_in, item, pid, to_json

import dash_cockpit
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell import style, tile
from dash_cockpit.shell.panels import PANEL


def _run(values, context):
    return [{"kind": "text", "data": "x"}]


BACKEND = {
    "id": "s",
    "groups": {
        "g": {"label": "G", "controls": [{"key": "n", "label": "N", "kind": "number"}]}
    },
    "views": {"v": {"label": "V", "run": _run, "description": "Told."}},
}


def _drawn():
    app = dash_cockpit.build(BACKEND, title="T")
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    return app, browser, state, browser.page(state)


def test_no_emoji_gear_is_drawn():
    app, _, _, page = _drawn()
    text = json.dumps(to_json(app.layout)) + json.dumps(page)
    assert "⚙" not in text and "ⓘ" not in text
    assert text.count("ck-ico ck-ico-settings") >= 2  # the tile's button and the rail


def test_the_gear_keeps_its_id_and_name():
    gear = to_json(tile.gear("s-2"))
    assert gear["props"]["id"] == cid("s-2", "menu", "settings")
    assert gear["props"]["aria-label"] == "Settings"
    assert gear["props"]["children"]["props"]["className"] == "ck-ico ck-ico-settings"


def test_the_info_button_is_the_same_flat_icon():
    button = json.dumps(to_json(tile.info_button("Told.")))
    assert "ck-ico ck-ico-info" in button


def test_the_icons_are_masks_in_the_text_colour():
    for name in ("settings", "info"):
        assert f".ck-ico-{name} {{ --ck-ico: url(" in style.ICONS


def test_settings_is_the_first_item_of_the_tile_menu_and_opens_the_settings():
    app, _, state, page = _drawn()
    main = page["ck-main"]["children"]
    keys = [i["key"] for i in ids_in(main, "menu") if i["node"] == "s-2"]
    assert keys == ["settings", "open", "refresh", "download", "about"]
    key = next(
        k
        for k in app.callback_map
        if k.startswith("..ck-drawer.opened") and "ck-open.data" in k
    )
    opened = cid("s-2", "menu", "open")
    gears = [cid(n, "menu", "settings") for n in ("s-1", "s-2")]
    response = dispatch(
        app,
        key,
        [[item(g, "n_clicks", 0) for g in gears], [item(opened, "n_clicks", 1)]],
        [item("ck-state", "data", state), item("ck-place", "data", None)],
        [*(item(i, p, out=True) for i, p in PANEL), item("ck-open", "data", out=True)],
        [pid(opened) + ".n_clicks"],
    )
    assert response["ck-open"]["data"] == "s-2"
    assert response["ck-drawer"]["opened"] is True


def test_the_hint_shows_the_icon():
    app, _, state, _ = _drawn()
    key = next(k for k in app.callback_map if "ck-aside-body.children" in k and k in [
        c["output"] for c in app._callback_list
        if [i["id"] for i in c["inputs"]] == ["ck-aside-open"]
    ])  # fmt: skip
    hint = dispatch(
        app,
        key,
        [item("ck-aside-open", "n_clicks", 1)],
        [item("ck-open", "data", None), item("ck-state", "data", state)],
        [item(i, p, out=True) for i, p in PANEL],
        ["ck-aside-open.n_clicks"],
    )
    body = json.dumps(hint["ck-aside-body"]["children"])
    assert "Click a tile's" in body and "ck-ico-settings" in body and "⚙" not in body
