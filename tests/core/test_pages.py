"""App pages: a template and tiles placed by node id, apart from the groups that share values."""

import pytest

from dash_cockpit.core.pages import (
    Page,
    as_pages,
    check_pages,
    missing,
    page_groups,
    page_of,
    placed,
    unplaced,
)

PAGES = [
    {
        "id": "overview",
        "label": "Overview",
        "template": ["a b"],
        "place": {"walk-2": "a", "walk-4": "b"},
    },
    Page("expert", "Expert", [["main"]], {"walk-2": "main"}),
]


def test_pages_are_read_and_place_tiles_in_the_order_of_their_areas(state):
    overview, expert = as_pages(PAGES)
    assert overview.template == (("a", "b"),) and expert.template == (("main",),)
    assert placed(overview, state) == [("walk-2", "a"), ("walk-4", "b")]
    # one tile on two pages
    assert placed(expert, state) == [("walk-2", "main")]
    assert check_pages(as_pages(PAGES), state) == []
    assert unplaced(as_pages(PAGES), state) == ["walk-5"]
    assert (
        page_of(as_pages(PAGES), "/expert").id == "expert"
        and page_of(as_pages(PAGES), "/nope").id == "overview"
    )
    assert page_of((), "/x") is None


def test_the_groups_of_a_page_are_those_its_tiles_sit_in(state):
    assert page_groups(state, ["walk-4"]) == ["walk-1", "walk-3"]
    assert page_groups(state, ["walk-2", "walk-5"]) == ["walk-1"]


def test_problems_against_a_state(state):
    pages = as_pages(
        [
            {
                "id": "p",
                "label": "P",
                "template": ["a b"],
                "place": {"walk-1": "a", "gone": "b"},
            }
        ]
    )
    assert check_pages(pages, state) == [
        "page 'p': 'walk-1' is a group, not a tile",
        "page 'p': no node 'gone'",
    ]
    assert missing(pages[0], state) == ["gone"] and placed(pages[0], state) == []


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ([{"id": "bad id", "label": "", "template": ["a"]}], "does not match"),
        (
            [
                {"id": "p", "label": "", "template": ["a"]},
                {"id": "p", "label": "", "template": ["a"]},
            ],
            "used twice",
        ),
        (
            [{"id": "p", "label": "", "template": ["a b", "a"]}],
            "rows of the same length",
        ),
        (
            [{"id": "p", "label": "", "template": ["a"], "place": {"walk-2": "z"}}],
            "not an area",
        ),
        (
            [
                {
                    "id": "p",
                    "label": "",
                    "template": ["a b"],
                    "place": {"walk-2": "a", "walk-4": "a"},
                }
            ],
            "two tiles in one area",
        ),
        ({"id": "p"}, "a list of pages"),
    ],
)
def test_pages_that_cannot_be_read(raw, message):
    with pytest.raises(ValueError, match=message):
        as_pages(raw)


def test_regions_place_groups_by_node_id_and_only_known_regions():
    from dash_cockpit.core.pages import REGIONS, as_regions, in_region

    state = {
        "v": 1,
        "nodes": [
            {"id": "q-1", "backend": "b", "group": "question", "values": {}},
            {"id": "s-1", "backend": "b", "group": "slice", "values": {}},
            {"id": "q-2", "backend": "b", "view": "net", "parent": "q-1", "values": {}},
        ],
    }
    assert REGIONS == ("left",)
    found = as_regions({"s-1": "left", "q-1": "left"}, state)
    # the order given, not the state's
    assert in_region(found, "left") == ["s-1", "q-1"] and in_region(found, "top") == []
    assert as_regions(None, state) == {}
    for bad, message in (
        ({"x-1": "left"}, "no node 'x-1'"),
        ({"q-2": "left"}, "is a tile"),
        ({"q-1": "right"}, "region 'right'"),
        (["q-1"], "mapping"),
    ):
        with pytest.raises(ValueError, match=message):
            as_regions(bad, state)
