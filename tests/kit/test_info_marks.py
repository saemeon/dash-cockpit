"""The kit's info: a control's ``help`` beside its label, an element's ``info`` under it or in its head."""

import json

from dash import html

from dash_cockpit.core.controls import Control
from dash_cockpit.kit import control_box, info_mark, render, render_elements


def _json(component) -> str:
    return json.dumps(component.to_plotly_json(), default=lambda c: c.to_plotly_json())


def _marked(text):
    return html.B(text, className="mark")


def test_a_control_without_help_is_drawn_as_before():
    box = control_box(Control("n", "N", "number"), "a-1")
    assert [type(c).__name__ for c in box.children] == ["Label", "Input"]
    assert "ck-info" not in _json(box)


def test_help_is_an_info_mark_beside_the_label():
    box = control_box(Control("n", "Steps", "number", help="Steps per walk."), "a-1")
    row, component = box.children
    label, mark = row.children
    assert label.children == "Steps" and component.id["key"] == "n"
    assert mark.title == "Steps per walk." and mark.className == "ck-info"


def test_help_goes_through_the_given_info_function():
    box = control_box(
        Control("w", "W", "switch", help="On: log scale."), "a-1", info=_marked
    )
    found = _json(box)
    assert '"className": "mark"' in found and "On: log scale." in found


def test_info_is_text_under_the_element_by_default():
    element = {"kind": "text", "data": "x", "caption": "c", "info": "Why x."}
    drawn = render(element, "a-1", 0)
    assert [c.className for c in drawn.children[1:]] == ["ck-caption", "ck-info"]
    assert drawn.children[-1].children == "Why x."


def test_info_goes_into_the_head_with_an_info_function():
    element = {"kind": "text", "data": "x", "title": "T", "info": "Why x."}
    drawn = render(element, "a-1", 0, info=_marked)
    head = drawn.children[0]
    assert head.className == "ck-head"
    assert [c.children for c in head.children] == ["T", "Why x."]
    assert "ck-info" not in _json(drawn)


def test_info_of_an_element_in_a_container_reaches_the_info_function():
    inner = {"kind": "text", "data": "x", "info": "Inner."}
    drawn = render_elements([{"kind": "stack", "data": [[inner]]}], "a-1", info=_marked)
    assert '"children": "Inner.", "className": "mark"' in _json(drawn[0])


def test_info_mark_is_focusable_and_named():
    mark = info_mark("Why.")
    assert mark.tabIndex == 0 and mark.title == "Why." and mark.children == "ⓘ"
