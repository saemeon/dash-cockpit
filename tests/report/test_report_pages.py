"""Reports of a page (D10): an app page's tiles in its areas' order, and an unknown page refused."""

import pytest

pytest.importorskip("dash_reportbuilder")

from dash_cockpit import report
from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.pages import Page


def _echo(values, context):
    return [{"kind": "text", "data": context["node"]}]


BACKENDS = {
    "p": as_backend(
        {
            "id": "p",
            "title": "P",
            "groups": {"g": {"label": "G"}},
            "views": {"v": {"label": "V", "run": _echo}},
        }
    )
}
STATE = {
    "v": 1,
    "nodes": [
        {"id": "p-1", "backend": "p", "group": "g", "values": {}},
        {"id": "p-2", "backend": "p", "view": "v", "parent": "p-1", "values": {}},
        {"id": "p-3", "backend": "p", "view": "v", "parent": "p-1", "values": {}},
        {"id": "p-4", "backend": "p", "view": "v", "parent": "p-1", "values": {}},
    ],
}
# the areas' order (c, a) is not the state's reading order (p-2, p-3, p-4)
PAGES = [
    Page(id="main", label="Main", template=["c a"], place={"p-2": "a", "p-4": "c"}),
    {"id": "other", "label": "Other", "template": ["a"], "place": {"p-3": "a"}},
]
CREATED = "2026-11-23T10:00:00Z"


def test_the_recipe_of_an_app_page_holds_its_tiles_in_its_areas_order():
    found = report.recipe(STATE, BACKENDS, page="main", pages=PAGES, created=CREATED)
    assert found["order"] == ["p-4", "p-2"]
    assert report.tiles(STATE, "other", pages=PAGES) == ["p-3"]


def test_an_unknown_app_page_is_refused():
    with pytest.raises(ValueError, match="no page 'nope'"):
        report.recipe(STATE, BACKENDS, page="nope", pages=PAGES)


def test_an_unknown_group_page_is_refused_not_the_first_page():
    with pytest.raises(ValueError, match="no page 'nope'"):
        report.recipe(STATE, BACKENDS, page="nope")
    assert report.tiles(STATE, "p-1") == ["p-2", "p-3", "p-4"]


def test_a_recipe_written_before_the_pinned_fallbacks_still_reads():
    from pathlib import Path

    old = Path(__file__).parent / "golden" / "two_series_recipe_v1_before_d8.json"
    found, notes = report.read(old.read_text())
    assert notes == [] and found["order"] == [
        "walk-2",
        "walk-6",
        "walk-4",
        "walk-7",
        "walk-5",
    ]
    assert found["state"]["nodes"][-1]["values"] == {}
