"""References in the shell: the ref control's choices from the state, the reference group in the sidebar, tiles re-run when it changes, a link keeping page and reference."""

import copy
import json
import urllib.parse

from shell_helpers import Browser, ids_in, load_example, to_json

from dash_cockpit.kit.ids import cid


def _browser() -> Browser:
    return Browser(load_example("pages").app)


def _held(browser: Browser, state: dict, path: str) -> dict:
    return {
        i["node"]: None
        for i in ids_in(browser.page(state, path)["ck-main"]["children"], "resolved")
    }


def test_the_reference_is_drawn_chosen_and_followed():
    browser = _browser()
    state = browser.hydrate("")["ck-state"]["data"]
    page = browser.page(state, "/overview")
    navbar = page["ck-navbar"]["children"]
    # the scenario's controls, then the baseline's (compared with, no tiles of its own)
    groups = list(dict.fromkeys(i["node"] for i in ids_in(navbar, "control")))
    assert groups == ["walk-1", "walk-5"]
    text = json.dumps(to_json(navbar))
    assert (
        '{"label": "Baseline", "value": "walk-5"}' in text
        and '{"label": "None", "value": ""}' in text
    )
    resolved = browser.router(state, _held(browser, state, "/overview"))
    assert "Compared with" in json.dumps(
        browser.tile(state, "walk-2", resolved["walk-2"])
    )
    assert "last level compared with" in json.dumps(
        browser.tile(state, "walk-4", resolved["walk-4"])
    )
    # a change of the baseline re-runs the scenario's tiles
    changed = browser.sync(
        state,
        [(cid("walk-5", "control", "trend"), 0.5)],
        cid("walk-5", "control", "trend"),
    )
    assert (
        next(n for n in changed["nodes"] if n["id"] == "walk-5")["values"]["trend"]
        == 0.5
    )
    assert set(browser.router(changed, resolved)) == {"walk-2", "walk-4", "walk-7"}
    # no reference: the baseline leaves the sidebar, the level draws one line
    alone = browser.sync(
        state,
        [(cid("walk-1", "control", "compare"), "")],
        cid("walk-1", "control", "compare"),
    )
    assert list(
        dict.fromkeys(
            i["node"]
            for i in ids_in(
                browser.page(alone, "/overview")["ck-navbar"]["children"], "control"
            )
        )
    ) == ["walk-1"]
    after = browser.router(alone, resolved)
    assert "Compared with" not in json.dumps(
        browser.tile(alone, "walk-2", after["walk-2"])
    )


def test_a_link_round_trip_keeps_the_page_and_the_reference():
    browser = _browser()
    state = browser.hydrate("")["ck-state"]["data"]
    changed = copy.deepcopy(state)
    next(n for n in changed["nodes"] if n["id"] == "walk-5")["values"]["seed"] = 7
    url = browser.link(changed, "/detail")
    fresh = _browser()
    opened = fresh.hydrate("?" + urllib.parse.urlsplit(url).query)
    assert opened["ck-url"]["pathname"] == "/detail"
    found = opened["ck-state"]["data"]
    assert (
        next(n for n in found["nodes"] if n["id"] == "walk-1")["values"]["compare"]
        == "walk-5"
    )
    assert next(n for n in found["nodes"] if n["id"] == "walk-5")["values"]["seed"] == 7
    resolved = fresh.router(found, _held(fresh, found, "/detail"))
    assert set(resolved) == {"walk-2", "walk-3", "walk-4"}
    assert "Compared with" in json.dumps(
        fresh.tile(found, "walk-2", resolved["walk-2"])
    )
