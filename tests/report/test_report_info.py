"""Info for readers in reports: a view's description under its tile's heading, an element's info as text under it."""

import pytest

pytest.importorskip(
    "dash_reportbuilder", reason="dash-reportbuilder not installed (extra report)"
)

from dash_reportbuilder import HeadingElement, ParagraphElement

from dash_cockpit import report
from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.state import start_state


def _run(values, context):
    return [
        {"kind": "text", "data": "42", "info": "Six times seven."},
        {"kind": "note", "data": "a note"},
        {
            "kind": "columns",
            "data": [[{"kind": "text", "data": "x", "info": "Inner."}]],
        },
    ]


BACKEND = as_backend(
    {
        "id": "r",
        "groups": {"g": {"label": "G"}},
        "views": {
            "told": {"label": "Told", "run": _run, "description": "The answer, told."},
            "plain": {"label": "Plain", "run": _run},
        },
    }
)


def _texts(items: list) -> list[tuple[str, str]]:
    return [
        (type(i).__name__, i.text)
        for i in items
        if isinstance(i, HeadingElement | ParagraphElement)
    ]


def test_description_and_info_are_text_in_the_report():
    backends = {"r": BACKEND}
    found = report.recipe(
        start_state(backends), backends, created="2026-11-24T00:00:00Z"
    )
    items, notes = report.elements(report.read(found)[0], backends)
    assert notes == []
    assert _texts(items) == [
        ("HeadingElement", "Told"),
        ("ParagraphElement", "The answer, told."),
        ("ParagraphElement", "42"),
        ("ParagraphElement", "Six times seven."),
        ("ParagraphElement", "x"),
        ("ParagraphElement", "Inner."),
        ("HeadingElement", "Plain"),
        ("ParagraphElement", "42"),
        ("ParagraphElement", "Six times seven."),
        ("ParagraphElement", "x"),
        ("ParagraphElement", "Inner."),
    ]
