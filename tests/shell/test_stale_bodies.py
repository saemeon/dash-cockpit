"""No stale bodies (BP §6.4): a tile's body comes with the hash of the values it ran for, and the browser shows it only while that is the tile's current ``resolved`` hash; a page change frees a held slider (``ck-live``)."""

import json
import shutil
import subprocess

import pytest
from shell_helpers import Browser, dispatch, item, key_of, load_example, pid

from dash_cockpit.kit.ids import cid


@pytest.fixture(scope="module")
def two():
    module = load_example("two_series")
    return module.app, module.START


def _result(app, state, node, resolved):
    key = next(
        k
        for k, v in app.callback_map.items()
        if '"role":"result"' in k
        and "@" not in k
        and any('"role":"resolved"' in i["id"] for i in v["inputs"])
    )
    response = dispatch(
        app,
        key,
        [item(cid(node, "resolved"), "data", resolved)],
        [item("ck-state", "data", state)],
        item(cid(node, "result"), "data", out=True),
        [pid(cid(node, "resolved")) + ".data"],
    )
    return response[pid(cid(node, "result"))]["data"]


def test_a_body_comes_with_the_hash_it_ran_for(two):
    app, start = two
    browser = Browser(app)
    resolved = browser.router(start, {"walk-2": None})["walk-2"]
    found = _result(app, start, "walk-2", resolved)
    assert found["hash"] == resolved["hash"] and found["body"]


def _run_js(function: str, *args: object) -> object:
    if shutil.which("node") is None:
        pytest.skip("node not installed: the clientside function is not run")
    code = (
        "const window = {dash_clientside: {no_update: '__no_update__', callback_context: {triggered: []}}};\n"
        f"const f = {function};\n"
        f"const out = f(...{json.dumps(list(args))});\n"
        "console.log(JSON.stringify(out === undefined ? null : out));\n"
    )
    out = subprocess.run(
        ["node", "-e", code], capture_output=True, text=True, timeout=30
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_browser_shows_a_body_only_for_the_current_hash():
    from dash_cockpit.shell import clientside

    body = [{"type": "Div", "namespace": "dash_html_components", "props": {}}]
    assert _run_js(clientside.SHOW, {"hash": "a", "body": body}, {"hash": "a"}) == body
    # an answer for older values (a slow run, a refresh begun before a change): dropped
    stale = _run_js(clientside.SHOW, {"hash": "a", "body": body}, {"hash": "b"})
    assert stale == "__no_update__"
    # a tile drawn before the router filled it
    assert _run_js(clientside.SHOW, {"hash": None, "body": body}, None) == body
    assert _run_js(clientside.SHOW, None, {"hash": "a"}) == "__no_update__"


def test_the_tile_and_its_refresh_write_the_result_and_the_browser_the_body(two):
    app, _ = two
    writers = [k for k in app.callback_map if '"role":"result"' in k]
    assert len(writers) == 3  # tile, refresh, timer
    shown = [v for k, v in app.callback_map.items() if '"role":"body"' in k]
    assert len(shown) == 1 and any(
        '"role":"result"' in i["id"] for i in shown[0]["inputs"]
    )


def test_a_page_change_frees_a_held_slider(two):
    from dash_cockpit.shell import clientside

    app, _ = two
    key = key_of(app, "ck-live.data@")
    assert [i["id"] for i in app.callback_map[key]["inputs"]] == ["ck-url"]
    assert _run_js(clientside.FREE, "/detail") is None
