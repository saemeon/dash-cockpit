"""Info for readers on the screen: a view's description, a control's help and an element's info, each in an (i) popover."""

import json

from shell_helpers import Browser, to_json

import dash_cockpit


def _run(values, context):
    return [
        {"kind": "text", "data": "42", "title": "Answer", "info": "Six times seven."},
        {"kind": "text", "data": "43"},
    ]


BACKEND = {
    "id": "i",
    "title": "I",
    "groups": {
        "g": {
            "label": "G",
            "controls": [
                {"key": "n", "label": "N", "kind": "number", "help": "Steps per walk."},
                {"key": "m", "label": "M", "kind": "number"},
            ],
        }
    },
    "views": {
        "told": {"label": "Told", "run": _run, "description": "The answer, told."},
        "plain": {"label": "Plain", "run": _run},
        "bare": {
            "label": "Bare",
            "run": _run,
            "chrome": False,
            "description": "Bare, told.",
        },
    },
}


def _popovers(tree: object) -> list[str]:
    """Return the text of each popover in a layout, in order."""
    found = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            if node.get("type") == "Popover":
                found.append(json.dumps(node))
                return
            for value in node.get("props", node).values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(to_json(tree))
    return found


def _drawn():
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    state = browser.hydrate("")["ck-state"]["data"]
    return browser, state, browser.page(state)


def test_a_tile_with_a_description_has_an_info_popover():
    _, _, page = _drawn()
    found = _popovers(page["ck-main"]["children"])
    assert len(found) == 2
    assert "The answer, told." in found[0] and "Bare, told." in found[1]
    assert '"aria-label": "About this"' in found[0]


def test_a_control_with_help_has_an_info_popover():
    _, _, page = _drawn()
    found = _popovers(page["ck-navbar"]["children"])
    assert len(found) == 1 and "Steps per walk." in found[0]


def test_an_element_with_info_has_an_info_popover():
    browser, state, _ = _drawn()
    resolved = browser.router(state, {"i-2": None})["i-2"]
    found = _popovers(browser.tile(state, "i-2", resolved))
    assert len(found) == 1 and "Six times seven." in found[0]


def test_a_long_info_text_scrolls_in_a_wider_popover():
    from dash_cockpit.shell import tile

    short = to_json(tile.info_button("Short."))
    long = to_json(tile.info_button("word " * 180))
    assert short["props"]["width"] == tile.INFO_WIDTH
    assert long["props"]["width"] == tile.INFO_WIDE > tile.INFO_WIDTH
    # the text sits in a box of at most a part of the window's height that scrolls,
    # and that takes the focus when the popover opens (the arrow keys scroll it)
    box = json.dumps(long)
    assert f'"maxHeight": "{tile.INFO_HEIGHT}"' in box and "vh" in tile.INFO_HEIGHT
    assert '"overflowY": "auto"' in box and '"tabIndex": "0"' in box
    assert long["props"]["trapFocus"] is True and long["props"]["returnFocus"] is True
    # never wider than the window
    assert '"maxWidth": "calc(100vw - 32px)"' in box
