"""The mix example: its backend conforms with its element kinds; a slider and a lock per walk, through Dash's update endpoint."""

import sys
import urllib.parse
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))

from shell_helpers import Browser, ids_in, load_example, pid

from dash_cockpit.core.backend import as_backend, check_backend
from dash_cockpit.core.saved import decode_link
from dash_cockpit.kit.ids import cid


@pytest.fixture(scope="module")
def modules():
    return load_example("mix"), load_example("elements"), load_example("app")


def test_the_mix_conforms_with_its_element_kinds(modules):
    mix, elements, _ = modules
    backend = as_backend(mix.BACKEND)
    assert check_backend(backend, kinds=elements.ELEMENTS) == []
    # without its kinds: "rows" and "chips" are unknown
    assert any("unknown element kind 'rows'" in p for p in check_backend(backend))
    assert any("unknown element kind 'chips'" in p for p in check_backend(backend))


def test_rebalance_keeps_the_locked_and_sums_to_100(modules):
    mix = modules[0]
    assert mix.rebalance({"a": 50, "b": 30, "c": 20}, set(), "a", 80) == {
        "a": 80,
        "b": 12,
        "c": 8,
    }
    assert mix.rebalance({"a": 50, "b": 30, "c": 20}, {"b"}, "a", 90) == {
        "a": 70,
        "b": 30,
        "c": 0,
    }
    assert mix.rebalance({"a": 50, "b": 30, "c": 20}, {"b", "c"}, "a", 10) == {
        "a": 50,
        "b": 30,
        "c": 20,
    }


def _page(browser: Browser, state: dict) -> tuple[dict, dict[str, dict]]:
    response = browser.page(state, "/mix-1")
    held = {
        i["node"]: None for i in ids_in(response["ck-main"]["children"], "resolved")
    }
    return response, browser.router(state, held)


def _group(state: dict) -> dict:
    return next(n for n in state["nodes"] if n["id"] == "mix-1")["values"]


def _part(browser: Browser, state: dict, on: str, target: str) -> dict:
    return next(
        i
        for i in ids_in(browser.tile(state, "mix-3"), "el")
        if i.get("on") == on and i["target"] == target
    )


def test_a_slider_sets_on_release_the_tiles_follow_and_a_lock_toggles(modules):
    app = modules[2].app
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    assert [n["id"] for n in state["nodes"] if n["backend"] == "mix"] == [
        "mix-1",
        "mix-2",
        "mix-3",
        "mix-4",
        "mix-5",
    ]
    page, resolved = _page(browser, state)
    assert set(resolved) == {"mix-2", "mix-3", "mix-4", "mix-5"}
    # the walk set last and the locks are hidden: held, not drawn
    drawn = [i["key"] for i in ids_in(page["ck-navbar"]["children"], "box")]
    assert "last" not in drawn and "locks" not in drawn and "w_a" in drawn
    slider = _part(browser, state, "release", "a")
    found, rev, _ = browser.events(
        state, pid(slider) + ".value", releases=[(slider, 80)]
    )
    assert _group(found) == {"w_a": 80, "w_b": 12, "w_c": 8, "last": "a"} and rev == 1
    # every tile of the group follows: the router redraws them all
    after = browser.router(found, {n: resolved[n] for n in resolved})
    assert set(after) == {"mix-2", "mix-3", "mix-4", "mix-5"}
    shares = browser.tile(found, "mix-5")
    assert "80" in str(shares) and "Set last: Walk A." in str(shares)
    # the lock: locked, the row's slider disabled and its action "unlock"; a chip removes it
    lock = _part(browser, found, "click", "a")
    locked, _, _ = browser.events(found, pid(lock) + ".n_clicks", clicks=[(lock, 1)])
    # the lock: one json value, the walk and the weight it was locked at
    assert (
        _group(locked)["locks"] == {"a": 80}
        and _part(browser, locked, "click", "a")["action"] == "unlock"
    )
    assert "Walk A locked at 80" in str(browser.tile(locked, "mix-3"))
    chip = _part(browser, locked, "click", "lock:a")
    assert chip["action"] == "remove"
    freed, _, _ = browser.events(locked, pid(chip) + ".n_clicks", clicks=[(chip, 1)])
    assert _group(freed)["locks"] == {}


def test_a_link_round_trips_with_a_node_span(modules):
    app = modules[2].app
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    state["nodes"][-1]["span"] = 2
    key = next(k for k in app.callback_map if "ck-copy.content" in k)
    from shell_helpers import dispatch, item

    inputs = [item("ck-copy", "n_clicks", 1)]
    states = [
        item("ck-state", "data", state),
        item("ck-url", "pathname", "/mix-1"),
        item("ck-url", "href", "http://localhost:8050/mix-1"),
        item("ck-sparse", "checked", False),
    ]
    outputs = [
        item("ck-copy", "content", out=True),
        item("ck-link", "href", out=True),
        item("ck-notes", "children", out=True),
    ]
    url = dispatch(app, key, inputs, states, outputs, ["ck-copy.n_clicks"])["ck-copy"][
        "content"
    ]
    search = "?" + urllib.parse.urlsplit(url).query
    found, page, notes = decode_link(search)
    assert page == "mix-1" and notes == [] and found["nodes"][-1]["span"] == 2
    response = browser.hydrate(search)
    assert (
        response["ck-state"]["data"]["nodes"][-1]["span"] == 2
        and response["ck-url"]["pathname"] == "/mix-1"
    )
    assert cid("mix-5", "resolved") in ids_in(
        browser.page(response["ck-state"]["data"], "/mix-1")["ck-main"]["children"],
        "resolved",
    )


def test_one_prepare_per_change_a_template_a_frameless_headline_and_columns(
    modules, caplog
):
    import json
    import logging

    from shell_helpers import to_json

    app = modules[2].app
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    page, resolved = _page(browser, state)
    main = json.dumps(to_json(page["ck-main"]["children"]))
    # the template: the dashboard's areas, the tiles in the order of their areas
    assert (
        '"--ck-areas": "\\"headline headline headline\\" \\"rows rows rows\\" \\"level level shares\\""'
        in main
    )
    assert [i["node"] for i in ids_in(page["ck-main"]["children"], "tile")] == [
        "mix-2",
        "mix-3",
        "mix-4",
        "mix-5",
    ]
    # the headline: no frame, three figures side by side
    assert "ck-bare" in main
    with caplog.at_level(logging.INFO, logger="random_walk"):
        bodies = {n: browser.tile(state, n, resolved[n]) for n in resolved}
        headline = json.dumps(bodies["mix-2"])
        assert '"ck-columns"' in headline and "Largest share" in headline
        changed = json.loads(json.dumps(state))
        _group(changed)["w_a"] = 60
        after = browser.router(changed, resolved)
        for n in after:
            browser.tile(changed, n, after[n])
    # one per change of the weights (the first values may be kept from an earlier test)
    assert len([r for r in caplog.records if "mix: prepared" in r.getMessage()]) in (
        1,
        2,
    )
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="random_walk"):
        _group(changed)["w_b"] = 25
        again = browser.router(changed, after)
        assert set(again) == {"mix-2", "mix-3", "mix-4", "mix-5"}
        for n in again:
            browser.tile(changed, n, again[n])
    assert len([r for r in caplog.records if "mix: prepared" in r.getMessage()]) == 1


def test_a_lock_round_trips_in_a_link(modules):
    from shell_helpers import dispatch, item

    app = modules[2].app
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    lock = _part(browser, state, "click", "b")
    locked, _, _ = browser.events(state, pid(lock) + ".n_clicks", clicks=[(lock, 1)])
    key = next(k for k in app.callback_map if "ck-copy.content" in k)
    states = [
        item("ck-state", "data", locked),
        item("ck-url", "pathname", "/mix-1"),
        item("ck-url", "href", "http://x/mix-1"),
        item("ck-sparse", "checked", True),
    ]
    outputs = [
        item("ck-copy", "content", out=True),
        item("ck-link", "href", out=True),
        item("ck-notes", "children", out=True),
    ]
    url = dispatch(
        app,
        key,
        [item("ck-copy", "n_clicks", 1)],
        states,
        outputs,
        ["ck-copy.n_clicks"],
    )["ck-copy"]["content"]
    found = browser.hydrate("?" + urllib.parse.urlsplit(url).query)["ck-state"]["data"]
    assert _group(found)["locks"] == {"b": 30}
