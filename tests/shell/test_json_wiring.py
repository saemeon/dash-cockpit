"""A ``json`` control in the app: hidden, not drawn; shown, drawn read-only and following the store."""

import json

from shell_helpers import Browser, ids_in, to_json

import dash_cockpit


def _run(values, context):
    return [{"kind": "text", "data": json.dumps(values["shown"])}]


BACKEND = {
    "id": "j",
    "title": "J",
    "groups": {"g": {"label": "G", "controls": [
        {"key": "pins", "label": "Pins", "kind": "json", "hidden": True},
        {"key": "shown", "label": "Shown", "kind": "json", "default": {"a": 1}},
    ]}},
    "views": {"v": {"label": "V", "run": _run}},
}  # fmt: skip


def test_hidden_not_drawn_shown_read_only():
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    state = browser.hydrate("")["ck-state"]["data"]
    navbar = browser.page(state)["ck-navbar"]["children"]
    assert [i["key"] for i in ids_in(navbar, "control")] == ["shown"]
    text = json.dumps(to_json(navbar))
    assert '"readOnly": true' in text and '"value": "{\\"a\\":1}"' in text
    changed = json.loads(json.dumps(state))
    changed["nodes"][0]["values"]["shown"] = {"b": [1, 2]}
    drawn = [(ids_in(navbar, "control")[0], '{"a":1}')]
    assert browser.follow(changed, drawn) == {("j-1", "shown"): '{"b":[1,2]}'}
