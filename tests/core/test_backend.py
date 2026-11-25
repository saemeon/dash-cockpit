"""Backends read by their names, and the conformance check."""

import pytest

from dash_cockpit.core.backend import (
    Backend,
    Lazy,
    View,
    as_backend,
    as_lazy,
    check_backend,
)
from dash_cockpit.core.controls import Control
from dash_cockpit.core.elements import check_element, table


def _text(values, context):
    return [{"kind": "text", "data": "ok"}]


def test_a_dataclass_and_a_mapping_read_alike():
    made = Backend("b", "B", {"v": View("V", _text, (Control("k", "K", "switch"),))})
    read = as_backend(
        {
            "id": "b",
            "title": "B",
            "views": {
                "v": {
                    "label": "V",
                    "run": _text,
                    "controls": [{"key": "k", "label": "K", "kind": "switch"}],
                }
            },
        }
    )
    assert as_backend(made) == read and check_backend(read) == []


@pytest.mark.parametrize(
    ("spec", "match"),
    [
        ({"id": "a b", "views": {}}, "does not match"),
        ({"id": "b", "views": {"v": {"label": "V"}}}, "not callable"),
        ({"id": "b", "views": [], "groups": {}}, "mappings"),
        ({"id": "b", "views": {}, "version": "1"}, "integer"),
        ({"id": "b", "views": {"v": {"run": _text, "ownable": "k"}}}, "list of keys"),
        ({"id": "b", "views": {"v": {"run": _text, "span": 3}}}, "'span' is one of"),
        ({"id": "b", "views": {"v": {"run": _text, "span": True}}}, "'span' is one of"),
        (
            {"id": "b", "views": {"v": {"run": _text, "events": "click"}}},
            "'events' is a list",
        ),
        (
            {"id": "b", "views": {"v": {"run": _text, "events": ["hover"]}}},
            "'events' is a list",
        ),
    ],
)
def test_as_backend_refuses_what_it_cannot_read(spec, match):
    with pytest.raises(ValueError, match=match):
        as_backend(spec)


def test_check_backend_reports_every_problem():
    def bad(values, context):
        return [{"kind": "chart", "data": object()}, {"kind": "figure", "data": [1]}]

    def raises(values, context):
        raise KeyError("x")

    backend = as_backend({
        "id": "b",
        "groups": {"g": {"label": "G", "controls": [{"key": "k", "label": "K", "kind": "number", "default": 99, "max": 10}]}},
        "views": {
            "bad": {"label": "Bad", "run": bad, "controls": [{"key": "k", "label": "K", "kind": "switch", "when": ["nope", [1]]}]},
            "raises": {"label": "R", "run": raises},
            "nolist": {"label": "N", "run": lambda v, c: {"kind": "text"}},
        },
    })  # fmt: skip
    problems = check_backend(backend)
    text = "\n".join(problems)
    for expected in (
        "default of 'k'",
        "undeclared ['nope']",
        "is a switch here and a number",
        "unknown element kind 'chart'",
        "not JSON",
        "not a dict",
        "run raised KeyError",
        "not a list",
    ):
        assert expected in text, expected


def test_ownable_is_read_and_checked():
    spec = {
        "id": "b",
        "groups": {
            "g": {
                "label": "G",
                "controls": [{"key": "k", "label": "K", "kind": "switch"}],
            }
        },
    }
    read = as_backend(
        {**spec, "views": {"v": {"run": _text, "ownable": ["k"]}, "w": {"run": _text}}}
    )
    assert (
        read.views["v"].ownable == ("k",)
        and read.views["w"].ownable is None
        and check_backend(read) == []
    )
    wrong = as_backend(
        {**spec, "views": {"v": {"run": _text, "ownable": ["k", "nope"]}}}
    )
    assert check_backend(wrong) == [
        "view 'v': 'ownable' names keys no group declares: ['nope']"
    ]


def test_lazy_backends_are_read_without_loading():
    def load():
        raise AssertionError("not loaded when read")

    assert (
        as_lazy({"id": "b", "load": load, "title": "B"})
        == Lazy("b", load, "B")
        == as_lazy(Lazy("b", load, "B"))
    )
    assert as_lazy({"id": "b", "views": {}}) is None
    with pytest.raises(ValueError, match="does not match"):
        as_lazy({"id": "a b", "load": load})
    with pytest.raises(ValueError, match="not callable"):
        as_lazy({"id": "b", "load": 1})


def test_elements():
    assert (
        check_element({"kind": "table", "data": table(["a"], [[float("nan")]])}) == []
    )
    assert check_element(
        {"kind": "table", "data": {"columns": ["a"], "rows": [[1, 2]]}}
    ) == ["table: a row's length differs from the columns'"]
    assert check_element({"kind": "figure", "data": {}, "table": {"columns": []}}) == [
        "table: needs 'columns' and 'rows' lists"
    ]
    assert check_element("x") == ["not an element: str"]


def test_registered_kinds_are_checked_as_json():
    chips = {
        "kind": "chips",
        "id": "binds",
        "data": {"items": [{"id": "a", "label": "A"}]},
        "table": table(["id"], [["a"]]),
    }
    assert check_element(chips) == ["unknown element kind 'chips'"]
    assert (
        check_element(chips, kinds={"chips": None}) == []
        and check_element(chips, kinds=["chips"]) == []
    )
    assert check_element({**chips, "data": {"x": {1, 2}}}, kinds=["chips"])[
        0
    ].startswith("not JSON")
    assert check_element({**chips, "table": {"columns": ["a"]}}, kinds=["chips"]) == [
        "table: needs 'columns' and 'rows' lists"
    ]
    backend = as_backend(
        {"id": "b", "views": {"v": {"run": lambda values, context: [chips]}}}
    )
    assert check_backend(backend) == [
        "view 'v', element 0: unknown element kind 'chips'"
    ]
    assert check_backend(backend, kinds=["chips"]) == []


def test_view_events_default_to_click_and_select():
    backend = as_backend(
        {
            "id": "b",
            "views": {"v": {"run": _text}, "w": {"run": _text, "events": ["relayout"]}},
        }
    )
    assert backend.views["v"].events == ("click", "select") and backend.views[
        "w"
    ].events == ("relayout",)


def test_folded_names_sections_and_is_checked():
    controls = [
        {"key": "a", "label": "A", "kind": "number", "default": 1, "section": "S"},
    ]
    backend = as_backend(
        {
            "id": "b",
            "title": "B",
            "groups": {"g": {"label": "G", "controls": controls, "folded": ["S"]}},
            "views": {
                "v": {
                    "label": "V",
                    "run": _text,
                    "controls": controls,
                    "folded": ("S",),
                }
            },
        }
    )
    assert backend.groups["g"].folded == ("S",) and backend.views["v"].folded == ("S",)
    assert check_backend(backend) == []
    with pytest.raises(ValueError, match="'folded' is a list of section names"):
        as_backend(
            {
                "id": "b",
                "title": "B",
                "views": {"v": {"label": "V", "run": _text, "folded": "S"}},
            }
        )
    unknown = as_backend(
        {
            "id": "b",
            "title": "B",
            "groups": {"g": {"label": "G", "controls": controls, "folded": ["T"]}},
            "views": {"v": {"label": "V", "run": _text}},
        }
    )
    assert any("'folded' names no section 'T'" in p for p in check_backend(unknown))
