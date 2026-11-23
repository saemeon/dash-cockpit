"""Positions in the layout grid: from a template, from spans, saved ones kept, a layout's changes."""

import pytest

pytest.importorskip("dash_snap_grid")

from dash_cockpit.grid import layout


def test_rows_of_a_height():
    assert layout.rows_of("auto") == 11 and layout.rows_of("tall") == 15
    # enough rows of 24 px with gaps of 16 px for the pixels
    assert (
        layout.rows_of(80) == 3
        and layout.rows_of(24) == 1
        and layout.rows_of("odd") == 11
    )


def test_from_template_spreads_the_columns_and_stacks_the_rows():
    found = layout.from_template(
        (("level", "level"), ("growth", "summary")),
        [("a", "level"), ("b", "growth"), ("c", "summary")],
        {"b": "tall"},
    )
    assert found == {"a": [0, 0, 12, 11], "b": [0, 11, 6, 15], "c": [6, 11, 6, 15]}
    # an area spanning rows takes their height; a tile of no area of the template is left out
    found = layout.from_template(
        (("a", "b"), ("a", "c")), [("x", "a"), ("y", "c"), ("z", "nowhere")], {}
    )
    assert found == {"x": [0, 0, 6, 22], "y": [6, 11, 6, 11]}


def test_from_spans_wraps_in_reading_order():
    found = layout.from_spans(
        [("a", 1, "auto"), ("b", 2, "tall"), ("c", "full", 80), ("d", 1, "auto")]
    )
    assert found == {
        "a": [0, 0, 4, 11],
        "b": [4, 0, 8, 15],
        "c": [0, 15, 12, 3],
        "d": [0, 18, 4, 11],
    }


def test_saved_positions_win_and_the_others_go_below():
    defaults = {"a": [0, 0, 4, 9], "b": [4, 0, 4, 9], "c": [8, 0, 4, 9]}
    found = layout.positions(
        {"a": [2, 3, 20, 5], "b": "bad", "gone": [0, 0, 1, 1]}, defaults
    )
    # clamped to the columns; the tiles without one moved below the saved ones
    assert found == {"a": [0, 3, 12, 5], "b": [4, 8, 4, 9], "c": [8, 8, 4, 9]}
    assert layout.positions({}, defaults) == defaults


def test_changed_keeps_the_moved_tiles_only():
    drawn = {"a": [0, 0, 6, 9], "b": [6, 0, 6, 9]}
    items = [
        {"i": "a", "x": 0, "y": 0, "w": 6, "h": 9},
        {"i": "b", "x": 0, "y": 9, "w": 12, "h": 4},
        {"i": "x", "x": 0, "y": 0, "w": 1, "h": 1},
        {"i": "a", "x": -1},
        "junk",
    ]
    assert layout.changed(items, drawn) == {"b": [0, 9, 12, 4]}
    assert layout.changed(None, drawn) == {}
