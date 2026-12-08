"""The kit: a component per control kind and per element kind, on the four-key id."""

import json

import plotly.utils
import pytest
from dash import dcc, html

from dash_cockpit.core.controls import CONTROL_KINDS, Control, coerce_one
from dash_cockpit.kit import (
    COMPONENTS,
    RENDERERS,
    cid,
    control_box,
    from_component,
    render,
    render_elements,
    to_component,
    with_kinds,
)
from dash_cockpit.kit.ids import pattern

CONTROLS = [
    Control("s", "S", "select", options=["a", "b"]),
    Control("m", "M", "multiselect", options=["a", "b"], default=["b"]),
    Control("r", "R", "radio", options=[(1, "one"), (2, "two")]),
    Control("c", "C", "checklist", options=["a", "b"]),
    Control("w", "W", "switch", default=True),
    Control("sl", "Sl", "slider", min=0, max=10, step=1, marks={0: "0", 10: "10"}),
    Control("rg", "Rg", "range", min=0, max=1, step=0.1),
    Control("n", "N", "number", min=0),
    Control("go", "Go", "action"),
]


def test_every_kind_has_a_component():
    assert set(COMPONENTS) == set(CONTROL_KINDS)


@pytest.mark.parametrize("control", CONTROLS, ids=lambda c: c.kind)
def test_a_control_round_trips_through_its_component(control):
    box = control_box(control, "walk-2")
    component = box.children[-1]
    role = "action" if control.kind == "action" else "control"
    assert component.id == cid("walk-2", role, control.key)
    if control.kind == "action":
        assert component.n_clicks == 0
        return
    value, note = coerce_one(control, from_component(control, component.value))
    assert note is None and value == coerce_one(control, None)[0]
    assert from_component(control, to_component(control, value)) == value


def test_hidden_control_and_switch_label():
    box = control_box(CONTROLS[4], "n1", False, shown=False)
    assert (
        box.style == {"display": "none"}
        and len(box.children) == 1
        and box.id == cid("n1", "box", "w")
    )
    assert isinstance(box.children[0], dcc.Checklist) and box.children[0].value == []


def test_ids():
    assert cid("walk-1", "body") == {
        "type": "ck",
        "node": "walk-1",
        "role": "body",
        "key": "",
    }
    assert pattern("menu", key="settings")["key"] == "settings"


FIGURE = {
    "kind": "figure",
    "id": "line",
    "data": {"data": [{"type": "scatter", "y": [1, 2]}], "layout": {}},
    "title": "Level",
}


def test_every_element_kind_renders():
    assert set(RENDERERS) == {"figure", "table", "text", "note", "columns", "stack"}
    graph = render(FIGURE, "walk-2", 0).children[1]
    assert isinstance(graph, dcc.Graph) and graph.id == cid("walk-2", "el", "line")
    assert (
        graph.figure["layout"]["uirevision"] == "walk-2"
        and FIGURE["data"]["layout"] == {}
    )
    table = render(
        {"kind": "table", "data": {"columns": ["a", "b"], "rows": [[1.23456, None]]}},
        "n",
        0,
    )
    assert isinstance(table.children[0], html.Table) and table.children[0].id == cid(
        "n", "item", "0"
    )
    assert json.loads(
        json.dumps(table.to_plotly_json(), default=lambda o: o.to_plotly_json())
    )
    assert isinstance(
        render({"kind": "text", "data": "hi"}, "n", 1).children[0], html.P
    )
    assert (
        render({"kind": "note", "data": "x"}, "n", 2).children[0].className == "ck-note"
    )


def test_unknown_kinds_and_failing_renderers_draw_notes():
    unknown = render({"kind": "chart", "data": 1}, "n", 3)
    assert unknown.className == "ck-note" and "chart" in unknown.children
    assert render("x", "n", 0).className == "ck-note"
    broken = render({"kind": "table", "data": "not a table"}, "n", 0)
    assert broken.className == "ck-note"
    assert len(render_elements([FIGURE, {"kind": "text", "data": "t"}], "n")) == 2


def _chips(element: dict, id_: dict) -> object:
    return html.Div(
        [html.Span(item["label"]) for item in element["data"]["items"]], id=id_
    )


def test_registered_kinds_render_and_unknown_kinds_stay_notes():
    renderers = with_kinds({"chips": _chips})
    assert (
        set(renderers)
        == {"figure", "table", "text", "note", "columns", "stack", "chips"}
        and "chips" not in RENDERERS
    )
    drawn = render(
        {
            "kind": "chips",
            "id": "binds",
            "data": {"items": [{"label": "A"}]},
            "title": "Binds",
        },
        "n",
        0,
        renderers=renderers,
    )
    assert drawn.className == "ck-element ck-chips" and drawn.children[1].id == cid(
        "n", "item", "binds"
    )
    assert render({"kind": "chips", "data": {}}, "n", 0).className == "ck-note"
    # a renderer that fails draws a note
    assert (
        render({"kind": "chips", "data": {}}, "n", 0, renderers=renderers).className
        == "ck-note"
    )
    # a kind of the kit may be replaced
    assert with_kinds({"text": _chips})["text"] is _chips and with_kinds(None) == dict(
        RENDERERS
    )
    for bad in ({"chips": "not a function"}, {"": _chips}, {1: _chips}):
        with pytest.raises(ValueError, match="element kind"):
            with_kinds(bad)


def test_part_ids_and_redraws():
    from dash_cockpit.kit.ids import part, part_pattern, redrawn

    id_ = part(cid("n", "item", "rows"), "a", "set", on="release", drawn=[1, 2])
    assert id_ == {
        "type": "ck",
        "node": "n",
        "role": "el",
        "key": "rows",
        "target": "a",
        "action": "set",
        "on": "release",
        "drawn": "[1, 2]",
    }
    assert (
        set(part_pattern("drag")) == set(id_) and part_pattern("drag")["on"] == "drag"
    )
    assert redrawn(id_, [1, 2]) and not redrawn(id_, [2, 1])
    number = part(cid("n", "item", "rows"), "a", "set", on="release", drawn=4)
    assert (
        redrawn(number, 4.0)
        and not redrawn(number, 4.5)
        and not redrawn(
            part(cid("n", "item", "r"), "a", "x", on="release", drawn=1), True
        )
    )
    with pytest.raises(ValueError, match="on is one of"):
        part(id_, "a", "set", on="hover")


def test_a_part_refuses_an_overlong_drawn_value_and_redrawn_ignores_one():
    from dash_cockpit.kit.ids import MAX_DRAWN, part, redrawn

    element = cid("n", "item", "rows")
    # a string of n characters is written as n + 2 (its quotes)
    fits = "x" * (MAX_DRAWN - 2)
    assert len(part(element, "a", "set", on="release", drawn=fits)["drawn"]) == 200
    assert redrawn(part(element, "a", "set", on="release", drawn=fits), fits)
    with pytest.raises(ValueError, match="drawn is at most 200 characters"):
        part(element, "a", "set", on="release", drawn=fits + "x")
    with pytest.raises(ValueError, match="drawn"):
        part(element, "a", "set", on="release", drawn=list(range(5000)))
    # an id not made by part (a client's): a longer drawn is never a redraw
    long = fits + "x"
    forged = {**part(element, "a", "set", on="release"), "drawn": json.dumps(long)}
    assert not redrawn(forged, long)


def test_a_slider_sends_on_release_or_while_it_moves():
    from dash_cockpit.core.controls import controls_of

    slow, live, span = controls_of([
        {"key": "a", "label": "A", "kind": "slider", "min": 0, "max": 1},
        {"key": "b", "label": "B", "kind": "slider", "min": 0, "max": 1, "updatemode": "drag"},
        {"key": "c", "label": "C", "kind": "range", "min": 0, "max": 1, "updatemode": "drag"},
    ])  # fmt: skip
    assert [
        control_box(c, "n").children[-1].updatemode for c in (slow, live, span)
    ] == ["mouseup", "drag", "drag"]
    with pytest.raises(ValueError, match="updatemode"):
        controls_of(
            [{"key": "a", "label": "A", "kind": "slider", "updatemode": "hover"}]
        )


def test_a_bad_kind_or_a_dark_figure_that_fails_draws_a_note():
    # an unhashable kind cannot be looked up
    unhashable = render({"kind": ["figure"], "data": 1}, "n", 0)
    assert unhashable.className == "ck-note" and "figure" in unhashable.children
    # with the dark scheme, a figure whose data is no dict fails in dark(), not in its renderer
    broken = render({"kind": "figure", "data": [1, 2]}, "n", 0, theme="dark")
    assert broken.className == "ck-note"
    assert (
        len(render_elements([{"kind": "figure", "data": "x"}], "n", theme="dark")) == 1
    )


def _ids(components: list) -> list:
    every = [c for top in components for c in [top, *top._traverse()]]
    found = [json.dumps(c.id, sort_keys=True) for c in every if getattr(c, "id", None)]
    return found


def test_element_ids_are_unique_in_a_tile():
    text = {"kind": "text", "data": "t"}
    same = render_elements([{**text, "id": "a"}, {**text, "id": "a"}], "n")
    ids = _ids(same)
    assert len(ids) == 2 and len(set(ids)) == 2
    assert json.loads(ids[0]) == cid("n", "item", "a")
    # an explicit "0" next to an element without an id at index 0
    clash = render_elements([text, {**text, "id": "0"}], "n")
    ids = _ids(clash)
    assert len(set(ids)) == 2 and json.loads(ids[0]) == cid("n", "item", "0")
    # an id inside a container that repeats one outside it
    nested = render_elements(
        [{**text, "id": "a"}, {"kind": "stack", "data": [[{**text, "id": "a"}]]}], "n"
    )
    ids = _ids(nested)
    assert len(ids) == len(set(ids))
    # a figure and a table may share a key: their roles differ
    pair = render_elements(
        [{"kind": "figure", "data": {}, "id": "a"}, {**text, "id": "a"}], "n"
    )
    assert [json.loads(i)["key"] for i in _ids(pair)] == ["a", "a"]


def test_the_kit_registries_are_read_only():
    with pytest.raises(TypeError):
        RENDERERS["chips"] = _chips  # type: ignore[index]
    with pytest.raises(TypeError):
        COMPONENTS["chips"] = lambda c, i, v: None  # type: ignore[index]
    assert "chips" not in RENDERERS and "chips" not in COMPONENTS
    merged = with_kinds({"chips": _chips})
    assert merged["chips"] is _chips and merged["text"] is RENDERERS["text"]


def test_a_note_shows_its_detail_folded_only_when_asked():
    noted = {
        "kind": "note",
        "data": "V: could not be computed.",
        "detail": "Traceback: boom",
    }
    shown = _text(render_elements([noted], "n", details=True))
    assert "Show error" in shown and "Traceback: boom" in shown
    hidden = _text(render_elements([noted], "n"))
    assert "V: could not be computed." in hidden and "boom" not in hidden
    # inside a container too
    nested = {"kind": "stack", "data": [[noted]]}
    assert "boom" not in _text(render_elements([nested], "n"))
    # a renderer that fails: its traceback, only when asked
    broken = {"kind": "table", "data": "not a table"}
    assert "Traceback" in _text(render_elements([broken], "n", details=True))
    assert "Traceback" not in _text(render_elements([broken], "n"))


def _text(components: list) -> str:
    return json.dumps(components, cls=plotly.utils.PlotlyJSONEncoder)
