"""The tile callbacks trust the state they run on, not the hash the client sends: a crafted request gets no body for another state and plants none, through Dash's update endpoint."""

import copy
import json

from shell_helpers import Browser, dispatch, item, pid, to_json

import dash_cockpit
from dash_cockpit.kit.ids import cid

RUNS: list[int] = []


def _run(values, context):
    RUNS.append(values["n"])
    return [{"kind": "text", "data": f"n is {values['n']}"}]


BACKEND = {
    "id": "t",
    "title": "T",
    "views": {
        "v": {
            "label": "V",
            "run": _run,
            "controls": [{"key": "n", "label": "N", "kind": "number", "default": 1}],
        }
    },
}
NODE = "t-1"


def _states(browser: Browser) -> tuple[dict, dict]:
    """Return the start state (n is 1) and a second state (n is 2)."""
    one = browser.hydrate("")["ck-state"]["data"]
    two = copy.deepcopy(one)
    (node,) = [n for n in two["nodes"] if n["id"] == NODE]
    node.setdefault("values", {})["n"] = 2
    return one, two


def _post(
    browser: Browser,
    state: dict,
    resolved: dict | None,
    *,
    role: str = "resolved",
    headers: dict | None = None,
) -> dict:
    """Return the ``result`` a tile callback answers: the tile's own (``role`` ``resolved``), its refresh (``menu``) or its timer (``interval``)."""
    out = item(cid(NODE, "result"), "data", out=True)
    held = item(cid(NODE, "resolved"), "data", resolved)
    whole = item("ck-state", "data", state)
    if role == "resolved":
        key = next(
            k
            for k in browser.app.callback_map
            if '"role":"result"' in k and "@" not in k
        )
        inputs, states, changed = [held], [whole], pid(held["id"]) + ".data"
    else:
        key = browser.by_input(role, "refresh" if role == "menu" else "")
        prop = "n_clicks" if role == "menu" else "n_intervals"
        id_ = cid(NODE, role, "refresh" if role == "menu" else "")
        inputs, states = [item(id_, prop, 1)], [held, whole]
        changed = pid(id_) + "." + prop
    body = {
        "output": key,
        "outputs": out,
        "inputs": inputs,
        "state": states,
        "changedPropIds": [changed],
    }
    if headers is None:
        return dispatch(browser.app, key, inputs, states, out, [changed])[
            pid(out["id"])
        ]["data"]
    response = browser.app.server.test_client().post(
        "/_dash-update-component", json=body, headers=headers
    )
    assert response.status_code == 200, response.data[:500]
    return response.get_json()["response"][pid(out["id"])]["data"]


def _text(result: dict) -> str:
    return json.dumps(to_json(result["body"]))


def _setup() -> tuple[Browser, dict, dict, dict, dict]:
    RUNS.clear()
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    one, two = _states(browser)
    resolved_one = browser.router(one, {NODE: None})[NODE]
    resolved_two = browser.router(two, {NODE: None})[NODE]
    assert resolved_one["hash"] != resolved_two["hash"]
    return browser, one, two, resolved_one, resolved_two


def test_a_crafted_request_plants_no_body_for_another_state():
    browser, one, _, resolved_one, _ = _setup()
    # crafted: the hash of the state "n is 1", sent with a state the router never saw
    three = copy.deepcopy(one)
    three["nodes"][[n["id"] for n in three["nodes"]].index(NODE)]["values"] = {"n": 3}
    _post(browser, three, resolved_one)
    # an honest request for "n is 1" gets the body of its own state
    honest = _post(browser, one, resolved_one)
    assert honest["hash"] == resolved_one["hash"]
    assert "n is 1" in _text(honest) and "n is 3" not in _text(honest)


def test_a_crafted_request_gets_no_body_kept_for_another_state():
    browser, one, two, resolved_one, resolved_two = _setup()
    _post(browser, one, resolved_one)  # "n is 1" is kept
    crafted = _post(browser, two, resolved_one)
    # the answer is for the state the server ran on, and says so in its hash
    assert "n is 2" in _text(crafted) and "n is 1" not in _text(crafted)
    assert crafted["hash"] == resolved_two["hash"]


def test_a_crafted_refresh_or_timer_plants_no_body_for_another_state():
    for role in ("menu", "interval"):
        browser, one, two, resolved_one, resolved_two = _setup()
        crafted = _post(browser, two, resolved_one, role=role)
        assert crafted["hash"] == resolved_two["hash"] and "n is 2" in _text(crafted)
        honest = _post(browser, one, resolved_one)
        assert "n is 1" in _text(honest), role


def test_an_honest_tile_drawn_again_does_not_run_again_and_a_refresh_does():
    browser, one, _, resolved_one, _ = _setup()
    first = _post(browser, one, resolved_one)
    again = _post(browser, one, resolved_one)
    assert first == again and RUNS == [1]
    _post(browser, one, resolved_one, role="menu")
    assert RUNS == [1, 1]
    # the refreshed answer is the one kept
    _post(browser, one, resolved_one)
    assert RUNS == [1, 1]


def test_a_request_id_does_not_split_the_kept_bodies():
    browser, one, _, resolved_one, _ = _setup()
    _post(browser, one, resolved_one, headers={"X-Request-ID": "a"})
    _post(browser, one, resolved_one, headers={"X-Request-ID": "b"})
    # the same user, language and state: one run, whatever id the proxy gave the request
    assert RUNS == [1]
    # another language is another body
    _post(browser, one, resolved_one, headers={"Accept-Language": "de"})
    assert RUNS == [1, 1]
