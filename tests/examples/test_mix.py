"""The mix example: its backend conforms with its element kinds; a slider and a lock per walk, through Dash's update endpoint."""

import sys
import urllib.parse
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))

from shell_helpers import Browser, ids_in, load_example, pid  # noqa: E402

from dash_cockpit.core.backend import as_backend, check_backend  # noqa: E402
from dash_cockpit.core.saved import decode_link  # noqa: E402
from dash_cockpit.kit.ids import cid  # noqa: E402


@pytest.fixture(scope="module")
def modules():
    return load_example("mix"), load_example("elements"), load_example("app")


def test_the_mix_conforms_with_its_element_kinds(modules):
    mix, elements, _ = modules
    backend = as_backend(mix.BACKEND)
    assert check_backend(backend, kinds=elements.ELEMENTS) == []
    # without its kinds: "rows" is the kit's container, and the example's data is no list of lists
    assert any("a rows element's data is not a list of lists" in p for p in check_backend(backend))
    assert any("unknown element kind 'chips'" in p for p in check_backend(backend))


def test_rebalance_keeps_the_locked_and_sums_to_100(modules):
    mix = modules[0]
    assert mix.rebalance({"a": 50, "b": 30, "c": 20}, set(), "a", 80) == {"a": 80, "b": 12, "c": 8}
    assert mix.rebalance({"a": 50, "b": 30, "c": 20}, {"b"}, "a", 90) == {"a": 70, "b": 30, "c": 0}
    assert mix.rebalance({"a": 50, "b": 30, "c": 20}, {"b", "c"}, "a", 10) == {"a": 50, "b": 30, "c": 20}


def _page(browser: Browser, state: dict) -> tuple[dict, dict[str, dict]]:
    response = browser.page(state, "/mix-1")
    held = {i["node"]: None for i in ids_in(response["ck-main"]["children"], "resolved")}
    return response, browser.router(state, held)


def _group(state: dict) -> dict:
    return next(n for n in state["nodes"] if n["id"] == "mix-1")["values"]


def _part(browser: Browser, state: dict, on: str, target: str) -> dict:
    return next(i for i in ids_in(browser.tile(state, "mix-2"), "el") if i.get("on") == on and i["target"] == target)


def test_a_slider_sets_on_release_the_tiles_follow_and_a_lock_toggles(modules):
    app = modules[2].app
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    assert [n["id"] for n in state["nodes"] if n["backend"] == "mix"] == ["mix-1", "mix-2", "mix-3", "mix-4"]
    page, resolved = _page(browser, state)
    assert set(resolved) == {"mix-2", "mix-3", "mix-4"}
    # the walk set last is hidden: held, not drawn
    assert "last" not in [i["key"] for i in ids_in(page["ck-navbar"]["children"], "box")]
    slider = _part(browser, state, "release", "a")
    found, rev, _ = browser.events(state, pid(slider) + ".value", releases=[(slider, 80)])
    assert _group(found) == {"w_a": 80, "w_b": 12, "w_c": 8, "last": "a"} and rev == 1
    # every tile of the group follows: the router redraws them all
    after = browser.router(found, {n: resolved[n] for n in resolved})
    assert set(after) == {"mix-2", "mix-3", "mix-4"}
    shares = browser.tile(found, "mix-4")
    assert "80" in str(shares) and "Set last: Walk A." in str(shares)
    # the lock: locked, the row's slider disabled and its action "unlock"; a chip removes it
    lock = _part(browser, found, "click", "a")
    locked, _, _ = browser.events(found, pid(lock) + ".n_clicks", clicks=[(lock, 1)])
    assert _group(locked)["locked"] == ["a"] and _part(browser, locked, "click", "a")["action"] == "unlock"
    chip = _part(browser, locked, "click", "lock:a")
    assert chip["action"] == "remove"
    freed, _, _ = browser.events(locked, pid(chip) + ".n_clicks", clicks=[(chip, 1)])
    assert _group(freed)["locked"] == []


def test_a_link_round_trips_with_a_node_span(modules):
    app = modules[2].app
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    state["nodes"][-1]["span"] = 2
    key = next(k for k in app.callback_map if "ck-copy.content" in k)
    from shell_helpers import dispatch, item

    inputs = [item("ck-copy", "n_clicks", 1)]
    states = [item("ck-state", "data", state), item("ck-url", "pathname", "/mix-1"), item("ck-url", "href", "http://localhost:8050/mix-1"), item("ck-sparse", "checked", False)]
    outputs = [item("ck-copy", "content", out=True), item("ck-link", "href", out=True), item("ck-notes", "children", out=True)]
    url = dispatch(app, key, inputs, states, outputs, ["ck-copy.n_clicks"])["ck-copy"]["content"]
    search = "?" + urllib.parse.urlsplit(url).query
    found, page, notes = decode_link(search)
    assert page == "mix-1" and notes == [] and found["nodes"][-1]["span"] == 2
    response = browser.hydrate(search)
    assert response["ck-state"]["data"]["nodes"][-1]["span"] == 2 and response["ck-url"]["pathname"] == "/mix-1"
    assert cid("mix-4", "resolved") in ids_in(browser.page(response["ck-state"]["data"], "/mix-1")["ck-main"]["children"], "resolved")
