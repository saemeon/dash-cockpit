"""A tile run again: the menu's "Refresh" and a view's timer (``View.refresh``), through Dash's update endpoint."""

import json

import pytest
from shell_helpers import Browser, dispatch, ids_in, item, pid, to_json

import dash_cockpit
from dash_cockpit.core.backend import as_backend
from dash_cockpit.kit.ids import cid

RUNS: list[str] = []
PREPARED: list[int] = []


def _prepare(values, context):
    PREPARED.append(values["n"])
    return values["n"]


def _run(values, context):
    RUNS.append(context["node"])
    return [{"kind": "text", "data": f"run {len(RUNS)}, shared {context['shared']}"}]


BACKEND = {
    "id": "r",
    "title": "R",
    "groups": {
        "g": {
            "label": "G",
            "controls": [{"key": "n", "label": "N", "kind": "number", "default": 1}],
            "prepare": _prepare,
        }
    },
    "views": {
        "still": {"label": "Still", "run": _run},
        "live": {"label": "Live", "run": _run, "refresh": 5},
    },
}


def _text(body: list) -> str:
    return json.dumps(to_json(body))


def _again(
    browser: Browser, role: str, prop: str, node: str, state: dict, resolved: dict
) -> list:
    key = browser.by_input(role, "refresh" if role == "menu" else "")
    id_ = cid(node, role, "refresh" if role == "menu" else "")
    response = dispatch(
        browser.app, key, [item(id_, prop, 1)], [item(cid(node, "resolved"), "data", resolved), item("ck-state", "data", state)],
        item(cid(node, "result"), "data", out=True), [pid(id_) + "." + prop],
    )  # fmt: skip
    found = response[pid(cid(node, "result"))]["data"]
    assert found["hash"] == resolved["hash"]
    return found["body"]


def test_refresh_and_the_timer_run_the_tile_again_and_keep_the_shared_step():
    RUNS.clear()
    PREPARED.clear()
    browser = Browser(dash_cockpit.build(BACKEND, title="T"))
    state = browser.hydrate("")["ck-state"]["data"]
    main = browser.page(state)["ck-main"]["children"]
    # a timer only for the view that asks, every 5 s
    (timer,) = ids_in(main, "interval")
    assert timer["node"] == "r-3" and '"interval": 5000' in json.dumps(to_json(main))
    assert [i["key"] for i in ids_in(main, "menu") if i["node"] == "r-2"] == [
        "settings",
        "open",
        "refresh",
        "download",
        "about",
    ]
    resolved = browser.router(state, {"r-2": None, "r-3": None})
    browser.tile(state, "r-2", resolved["r-2"])
    assert "run 2" in _text(
        _again(browser, "menu", "n_clicks", "r-2", state, resolved["r-2"])
    )
    assert "run 3" in _text(
        _again(browser, "interval", "n_intervals", "r-3", state, resolved["r-3"])
    )
    assert RUNS == ["r-2", "r-2", "r-3"] and PREPARED == [1]


def test_refresh_is_checked():
    with pytest.raises(ValueError, match="'refresh' is None or seconds"):
        as_backend(
            {**BACKEND, "views": {"v": {"label": "V", "run": _run, "refresh": 0}}}
        )
    with pytest.raises(ValueError, match="'refresh'"):
        as_backend(
            {**BACKEND, "views": {"v": {"label": "V", "run": _run, "refresh": True}}}
        )
