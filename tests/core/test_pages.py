"""App pages: a template and tiles placed by node id, apart from the groups that share values."""

import pytest

from dash_cockpit.core.pages import (
    ICON_SIZE,
    Page,
    as_pages,
    check_pages,
    missing,
    page_by_path,
    page_groups,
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
        page_by_path(as_pages(PAGES), "/expert").id == "expert"
        and page_by_path(as_pages(PAGES), "/nope").id == "overview"
    )
    assert page_by_path((), "/x") is None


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


def test_a_page_icon_is_a_short_text_or_emoji_and_optional():
    plain, chart, flag = as_pages(
        [
            {"id": "a", "label": "A", "template": ["x"]},
            {"id": "b", "label": "B", "template": ["x"], "icon": "📈"},
            # an emoji of several code points (a flag) counts as one icon
            Page("c", "C", [["x"]], icon=" 🇨🇭 "),
        ]
    )
    assert plain.icon is None and chart.icon == "📈" and flag.icon == "🇨🇭"
    assert ICON_SIZE == 8
    for bad in ("", "   ", "too long!", 3):
        with pytest.raises(ValueError, match="icon"):
            as_pages([{"id": "a", "label": "A", "template": ["x"], "icon": bad}])
