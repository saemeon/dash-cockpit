"""A group's shared step in the app: the tiles of a group, each its own request, cause one prepare per change."""

import copy

from shell_helpers import Browser, ids_in

import dash_cockpit

CALLS: list[int] = []


def _prepare(values, context):
    CALLS.append(values["n"])
    return values["n"] * 100


def _run(values, context):
    return [{"kind": "text", "data": f"{context['shared']} {values['n']}"}]


BACKEND = {
    "id": "s",
    "title": "Shared",
    "groups": {
        "g": {
            "label": "G",
            "controls": [
                {"key": "n", "label": "N", "kind": "number", "default": 1, "step": 1}
            ],
            "prepare": _prepare,
        }
    },
    "views": {k: {"label": k, "run": _run} for k in ("a", "b", "c", "d")},
}


def _text(body: list) -> str:
    return body[0]["props"]["children"][0]["props"]["children"]


def test_four_tiles_one_prepare_per_change_and_an_owned_key_still_follows_the_group():
    CALLS.clear()
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    state = browser.hydrate("")["ck-state"]["data"]
    held = {
        i["node"]: None
        for i in ids_in(browser.page(state)["ck-main"]["children"], "resolved")
    }
    resolved = browser.router(state, held)
    assert [_text(browser.tile(state, n, resolved[n])) for n in resolved] == [
        "100 1"
    ] * 4
    assert CALLS == [1]
    changed = copy.deepcopy(state)
    changed["nodes"][0]["values"]["n"] = 2
    # a tile that owns n: its values stay, its shared step follows the group
    changed["nodes"][1]["values"]["n"] = 1
    after = browser.router(changed, resolved)
    assert set(after) == set(resolved)
    assert [_text(browser.tile(changed, n, after[n])) for n in after] == [
        "200 1",
        "200 2",
        "200 2",
        "200 2",
    ]
    assert CALLS == [1, 2]
