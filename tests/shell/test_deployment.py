"""The request's context for views: user, locale and request id, when known; none headless."""

import json

from flask import g
from shell_helpers import Browser, item, pid

import dash_cockpit
from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.state import run_node
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell.deployment import deployment


def _context(values, context):
    shown = {k: context[k] for k in ("user", "locale", "request_id") if k in context}
    return [{"kind": "text", "data": json.dumps(shown, sort_keys=True)}]


BACKEND = {"id": "d", "title": "D", "views": {"v": {"label": "V", "run": _context}}}


def _tile(app, state, headers) -> str:
    key = next(k for k in app.callback_map if '"role":"result"' in k and "@" not in k)
    body = {
        "output": key, "outputs": item(cid("d-1", "result"), "data", out=True), "inputs": [item(cid("d-1", "resolved"), "data", {"values": {}})],
        "state": [item("ck-state", "data", state)], "changedPropIds": [pid(cid("d-1", "resolved")) + ".data"],
    }  # fmt: skip
    response = app.server.test_client().post(
        "/_dash-update-component", json=body, headers=headers
    )
    found = response.get_json()["response"][pid(cid("d-1", "result"))]["data"]["body"]
    return found[0]["props"]["children"][0]["props"]["children"]


def test_a_view_gets_the_requests_locale_id_and_user():
    app = dash_cockpit.build(BACKEND, title="T")

    @app.server.before_request
    def _auth():
        g.cockpit_user = "ada"

    state = Browser(app).hydrate("")["ck-state"]["data"]
    found = json.loads(
        _tile(app, state, {"Accept-Language": "de-CH,de;q=0.9", "X-Request-ID": "r-42"})
    )
    assert found == {"locale": "de-CH", "request_id": "r-42", "user": "ada"}


def test_absent_keys_and_headless_get_none():
    app = dash_cockpit.build(BACKEND, title="T")
    state = Browser(app).hydrate("")["ck-state"]["data"]
    assert json.loads(_tile(app, state, {})) == {}
    assert deployment() == {}  # outside a request
    backends = {"d": as_backend(BACKEND)}
    assert run_node(state, "d-1", backends)[0]["data"] == "{}"
    assert (
        run_node(
            state,
            "d-1",
            backends,
            deployment={"locale": "fr", "other": 1, "user": None},
        )[0]["data"]
        == '{"locale": "fr"}'
    )
