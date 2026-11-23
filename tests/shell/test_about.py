"""A tile's "About": its view's and backend's description and links in the app's one dialog."""

import json

import pytest
from shell_helpers import Browser, dispatch, item, pid, to_json

import dash_cockpit
from dash_cockpit.core.backend import as_backend
from dash_cockpit.kit.ids import cid


def _run(values, context):
    return [{"kind": "text", "data": "x"}]


BACKEND = {
    "id": "a",
    "title": "Amounts",
    "description": "Amounts by month.",
    "link": "https://example.org/amounts",
    "groups": {"g": {"label": "G"}},
    "views": {
        "level": {
            "label": "Level",
            "run": _run,
            "description": "The level over time.",
            "link": "/source/level",
        },
        "bare": {"label": "Bare", "run": _run},
    },
}


def _about(browser: Browser, state: dict, node: str) -> dict:
    key = browser.by_input("menu", "about")
    menus = [cid(n, "menu", "about") for n in ("a-2", "a-3")]
    inputs = [[item(m, "n_clicks", 1 if m["node"] == node else 0) for m in menus]]
    outputs = [
        item("ck-about", "opened", out=True),
        item("ck-about", "title", out=True),
        item("ck-about-body", "children", out=True),
    ]
    return dispatch(
        browser.app,
        key,
        inputs,
        [item("ck-state", "data", state)],
        outputs,
        [pid(cid(node, "menu", "about")) + ".n_clicks"],
    )


def test_about_shows_the_view_and_the_backend():
    app = dash_cockpit.build(BACKEND, title="T")
    assert "ck-about" in json.dumps(to_json(app.layout))
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    found = _about(browser, state, "a-2")
    text = json.dumps(found["ck-about-body"]["children"])
    assert found["ck-about"] == {"opened": True, "title": "Level"}
    for part in (
        "The level over time.",
        "/source/level",
        "Amounts by month.",
        "https://example.org/amounts",
        "Amounts",
    ):
        assert part in text
    bare = json.dumps(_about(browser, state, "a-3")["ck-about-body"]["children"])
    assert "The level over time." not in bare and "Amounts by month." in bare


@pytest.mark.parametrize("link", ["javascript:alert(1)", "//evil.org", "ftp://x", 3])
def test_links_are_http_or_a_path(link):
    with pytest.raises(ValueError, match="'link' is a link"):
        as_backend({**BACKEND, "link": link})
    with pytest.raises(ValueError, match="'link' is a link"):
        as_backend(
            {**BACKEND, "views": {"v": {"label": "V", "run": _run, "link": link}}}
        )
