"""One page model (H2): without app pages, each top-level group is a ``Page`` with ``group`` set; every page feature reads ``Cockpit.pages``."""

from shell_helpers import Browser, ids_in, load_example

from dash_cockpit.core.pages import Page
from dash_cockpit.shell import app as shell_app
from dash_cockpit.shell.context import Cockpit
from dash_cockpit.shell.options import options


def _cockpit(module: object) -> Cockpit:
    found, _ = shell_app.load(module.BACKEND)
    return Cockpit(found, module.START, options(module.START, title="T"))


def test_group_pages_are_pages_with_their_group():
    two = load_example("two_series")
    cockpit = _cockpit(two)
    pages = cockpit.pages(two.START)
    # the top-level groups, in order; the nested group "walk-3" is no page
    assert pages == (
        Page(id="walk-1", label="Seed 1", template=(), group="walk-1"),
    )
    assert cockpit.page(two.START, "/nowhere") == pages[0]
    # the page's tiles as drawn: its group's, then the loose tile of the first page
    assert cockpit.page_tiles(two.START, pages[0]) == [
        "walk-2",
        "walk-6",
        "walk-4",
        "walk-7",
        "walk-5",
    ]


def test_group_pages_follow_the_state_in_force():
    two = load_example("two_series")
    cockpit = _cockpit(two)
    # a link may hold other top-level groups: its pages are those
    moved = {
        **two.START,
        "nodes": [
            {**n, "parent": None} if n["id"] == "walk-3" else n
            for n in two.START["nodes"]
        ],
    }
    assert [p.id for p in cockpit.pages(moved)] == ["walk-1", "walk-3"]
    assert cockpit.page(moved, "/walk-3").label == "Seed 2"
    assert cockpit.page({"v": 1, "nodes": []}, "/") is None


def test_a_group_page_draws_as_before_with_links_and_rail():
    two = load_example("two_series")
    browser = Browser(two.app)
    state = browser.hydrate("")["ck-state"]["data"]
    drawn = browser.page(state, "/")
    assert drawn["ck-drawn"]["data"][0] == "walk-1"
    # the group's tiles, the loose tile of the first page, then the nested group's band
    assert [i["node"] for i in ids_in(drawn["ck-main"]["children"], "tile")] == [
        "walk-2",
        "walk-6",
        "walk-5",
        "walk-4",
        "walk-7",
    ]
    assert "Seed 1" in str(drawn["ck-nav"]["children"])
    assert "Se" in str(drawn["ck-nav-rail"]["children"])
