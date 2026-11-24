"""App pages in the shell: each page its template and placed tiles, the navbar its tiles' groups, one run for a tile on two pages, links naming a page id."""

import json
import urllib.parse

import pytest
from shell_helpers import Browser, ids_in, to_json

import dash_cockpit
from dash_cockpit.core.saved import decode_link

RUNS: list[str] = []


def _run(values, context):
    RUNS.append(context["node"])
    return [{"kind": "text", "data": f"{context['node']} n={values['n']}"}]


BACKEND = {
    "id": "p",
    "title": "P",
    "groups": {
        "g": {
            "label": "Scenario",
            "controls": [{"key": "n", "label": "N", "kind": "number", "default": 1}],
        }
    },
    "views": {
        k: {"label": k.title(), "run": _run}
        for k in ("level", "growth", "table", "extra")
    },
}
START = {
    "v": 1,
    "nodes": [
        {"id": "p-1", "backend": "p", "group": "g", "values": {}},
        {"id": "p-2", "backend": "p", "view": "level", "parent": "p-1", "values": {}},
        {"id": "p-3", "backend": "p", "view": "growth", "parent": "p-1", "values": {}},
        {"id": "p-4", "backend": "p", "view": "table", "parent": "p-1", "values": {}},
        {"id": "p-5", "backend": "p", "view": "extra", "values": {}},
    ],
}
PAGES = [
    {
        "id": "overview",
        "label": "Overview",
        "template": ["level growth"],
        "place": {"p-2": "level", "p-3": "growth"},
    },
    {
        "id": "expert",
        "label": "Expert",
        "template": ["level", "table"],
        "place": {"p-2": "level", "p-4": "table"},
    },
]


def _tiles(main: list) -> list[str]:
    return [i["node"] for i in ids_in(main, "tile")]


def test_pages_draw_their_tiles_and_the_groups_they_sit_in():
    app = dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES)
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    first = browser.page(state, "/")
    assert _tiles(first["ck-main"]["children"]) == ["p-2", "p-3"]
    text = json.dumps(first["ck-main"]["children"])
    assert (
        '"--ck-areas": "\\"level growth\\""' in text
        and "Not on any page: Extra." in text
    )
    # the header's links name the pages; the navbar holds the group's controls
    assert [n["props"]["href"] for n in first["ck-nav"]["children"]] == [
        "/overview",
        "/expert",
    ]
    assert [
        (i["node"], i["key"]) for i in ids_in(first["ck-navbar"]["children"], "control")
    ] == [("p-1", "n")]
    expert = browser.page(state, "/expert")
    assert _tiles(expert["ck-main"]["children"]) == ["p-2", "p-4"]
    assert "Not on any page" not in json.dumps(expert["ck-main"]["children"])


def test_a_tile_on_two_pages_shows_the_same_values_from_one_run():
    RUNS.clear()
    browser = Browser(dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES))
    state = browser.hydrate("")["ck-state"]["data"]
    overview = browser.router(
        state,
        {
            i["node"]: None
            for i in ids_in(
                browser.page(state, "/overview")["ck-main"]["children"], "resolved"
            )
        },
    )
    shown = browser.tile(state, "p-2", overview["p-2"])
    # the other page draws the tile anew, its store empty: the router fills it, the tile is not run again
    expert = browser.router(
        state,
        {
            i["node"]: None
            for i in ids_in(
                browser.page(state, "/expert")["ck-main"]["children"], "resolved"
            )
        },
    )
    assert expert["p-2"] == overview["p-2"]
    assert browser.tile(state, "p-2", expert["p-2"]) == shown and RUNS == ["p-2"]


def test_a_link_names_the_page_and_opens_it():
    app = dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES)
    browser = Browser(app)
    state = browser.hydrate("")["ck-state"]["data"]
    url = browser.link(state, "/expert")
    search = "?" + urllib.parse.urlsplit(url).query
    found, page, _ = decode_link(search)
    assert page == "expert" and [n["id"] for n in found["nodes"]] == [
        n["id"] for n in START["nodes"]
    ]
    fresh = Browser(dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES))
    opened = fresh.hydrate(search)
    assert opened["ck-url"]["pathname"] == "/expert"
    assert _tiles(
        fresh.page(opened["ck-state"]["data"], "/expert")["ck-main"]["children"]
    ) == ["p-2", "p-4"]


def test_a_link_without_a_placed_tile_names_it_and_bad_pages_fail_at_build():
    browser = Browser(dash_cockpit.build(BACKEND, title="T", start=START, pages=PAGES))
    state = browser.hydrate("")["ck-state"]["data"]
    state["nodes"] = [n for n in state["nodes"] if n["id"] != "p-3"]
    assert "no tile 'p-3'" in json.dumps(
        to_json(browser.page(state, "/overview")["ck-main"]["children"])
    )
    with pytest.raises(ValueError, match="no node 'p-9'"):
        dash_cockpit.build(
            BACKEND,
            title="T",
            start=START,
            pages=[{"id": "x", "label": "X", "template": ["a"], "place": {"p-9": "a"}}],
        )


def test_the_pages_example_places_the_level_on_both_pages():
    from shell_helpers import load_example

    browser = Browser(load_example("pages").app)
    state = browser.hydrate("")["ck-state"]["data"]
    assert _tiles(browser.page(state, "/overview")["ck-main"]["children"]) == [
        "walk-7",
        "walk-2",
        "walk-4",
    ]
    assert _tiles(browser.page(state, "/detail")["ck-main"]["children"]) == [
        "walk-2",
        "walk-3",
        "walk-4",
    ]
