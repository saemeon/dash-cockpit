"""Controls: coercion never raises and gives JSON-plain values; visibility from ``when``.

The first tests follow an older dashboard's test (``test_controls_are_coerced_shown_and_routed``),
copied onto standalone controls.
"""

import json

import pytest

from dash_cockpit.core.controls import (
    Control,
    coerce,
    coerce_one,
    controls_of,
    default,
    defaults,
    visible,
)

STAT = Control(
    "stat",
    "Statistic",
    "multiselect",
    default=["median"],
    options={"median": "Median", "quantile": "Quantile", "huber": "Huber"},
)
Q = Control(
    "q",
    "Quantiles",
    "range",
    default=[0.1, 0.9],
    min=0.0,
    max=1.0,
    step=0.05,
    when=("stat", ("quantile",)),
)
HUBER_C = Control(
    "c",
    "Huber c",
    "slider",
    default=1.5,
    min=0.5,
    max=3.0,
    step=0.5,
    when=("stat", ("huber",)),
)
MIN_COUNT = Control("min_count", "Minimum", "number", default=100, min=0, step=1)
K = Control("k", "k", "slider", default=2, min=1, max=5, step=1)
VIEW = Control("view", "View", "select", options={"fan": "Fan", "ridges": "Ridges"})
SMOOTH = Control(
    "smooth", "Smooth", "switch", when=(frozenset({"view", "view2"}), ("ridges",))
)
ALL = [STAT, Q, HUBER_C, MIN_COUNT, K, VIEW, SMOOTH]


def test_coerce_clamps_sorts_and_drops_unknown_choices():
    values, notes = coerce(
        ALL, {"min_count": -5, "q": [0.9, 0.1], "stat": ["nothing"], "k": "3"}
    )
    assert (
        values["min_count"] == 0
        and values["q"] == [0.1, 0.9]
        and values["stat"] == ["median"]
        and values["k"] == 3
    )
    # the minimum clamped, the unknown statistic noted (none left: the default)
    assert len(notes) == 2
    assert values == json.loads(json.dumps(values))


def test_visible_follows_when():
    values, _ = coerce(ALL, {})
    shown = visible(ALL, values)
    assert not shown["q"] and not shown["c"] and not shown["smooth"] and shown["stat"]
    shown = visible(
        ALL, {**values, "stat": ["median", "quantile", "huber"], "view": "ridges"}
    )
    assert shown["q"] and shown["c"] and shown["smooth"]
    # a frozenset of keys: any of them
    assert visible([SMOOTH], {"view2": "ridges"})["smooth"]
    # an unhashable value never raises
    assert visible([Q], {"stat": [{"a": 1}]}) == {"q": False}


def test_defaults_of_each_kind():
    assert default(VIEW) == "fan"
    assert default(Control("x", "x", "checklist", options=[1, 2])) == []
    assert default(Control("x", "x", "slider", min=3, max=9)) == 3
    assert default(Control("x", "x", "range", min=3, max=9)) == [3, 9]
    assert default(Control("x", "x", "switch")) is False
    assert default(Control("x", "x", "action")) is None
    assert defaults([VIEW, Control("go", "Go", "action")]) == {"view": "fan"}


@pytest.mark.parametrize(
    "value",
    [
        [[1, 2]],
        {"a": 1},
        [{"a": 1}],
        object(),
        float("nan"),
        float("inf"),
        "x" * 2000,
        ("a",),
        b"bytes",
    ],
)
def test_coerce_one_never_raises(value):
    for control in [
        *ALL,
        Control("r", "R", "radio", options=["a", "b"]),
        Control("cl", "C", "checklist", options=["a"]),
    ]:
        result, _ = coerce_one(control, value)
        json.dumps(result, allow_nan=False)


def test_wrong_types_take_the_default_with_a_note():
    assert coerce_one(VIEW, ["ridges"]) == (
        "fan",
        "View: ['ridges'] is not a single value",
    )
    assert coerce_one(K, True)[0] == 2 and coerce_one(K, True)[1]
    assert coerce_one(SMOOTH, "yes")[0] is False and coerce_one(SMOOTH, "yes")[1]
    assert coerce_one(K, float("nan"))[0] == 2
    assert coerce_one(VIEW, "x" * 2000) == ("fan", "View: text too long")


def test_choices_are_strict_and_canonical():
    numbered = Control("n", "N", "select", options=[(1, "one"), (2, "two")])
    assert coerce_one(numbered, 2) == (2, None)
    # True is not 1
    assert coerce_one(numbered, True)[0] == 1 and coerce_one(numbered, True)[1]
    empty = Control(
        "e", "E", "select", options=[("", "Nothing"), ("a", "A")], default="a"
    )
    assert coerce_one(empty, "") == ("", None)
    assert coerce_one(VIEW, "") == ("fan", None)
    assert coerce_one(
        Control("cl", "C", "checklist", options=["a", "b"]), ["b", "b", "a"]
    ) == (["b", "a"], None)


def test_numbers():
    assert coerce_one(K, 9) == (5, "k: at most 5")
    assert coerce_one(HUBER_C, 1.0) == (1.0, None)
    assert coerce_one(MIN_COUNT, "") == (100, None)
    assert coerce_one(Q, [0.5]) == ([0.1, 0.9], "Quantiles: [0.5] is not a range")
    assert coerce_one(Q, (0.7, 0.2)) == ([0.2, 0.7], None)


def test_controls_of_reads_mappings_and_refuses_mistakes():
    found = controls_of(
        [
            {
                "key": "a",
                "label": "A",
                "kind": "select",
                "options": {"x": "X"},
                "when": ["b", [1]],
            }
        ]
    )
    assert found[0].options == (("x", "X"),) and found[0].when == ("b", (1,))
    with pytest.raises(ValueError, match="unknown fields"):
        controls_of([{"key": "a", "label": "A", "kind": "select", "colour": 1}])
    with pytest.raises(ValueError, match="unknown kind"):
        controls_of([{"key": "a", "label": "A", "kind": "date"}])
    with pytest.raises(ValueError, match="twice"):
        controls_of([K, K])


def test_sections_in_first_seen_order_the_unsectioned_first():
    from dash_cockpit.core.controls import sections

    found = controls_of([
        {"key": "a", "label": "A", "kind": "switch", "section": "Series"},
        {"key": "b", "label": "B", "kind": "switch"},
        {"key": "c", "label": "C", "kind": "switch", "section": "Filters"},
        {"key": "d", "label": "D", "kind": "switch", "section": "Series"},
    ])  # fmt: skip
    assert [(name, [c.key for c in members]) for name, members in sections(found)] == [
        ("", ["b"]),
        ("Series", ["a", "d"]),
        ("Filters", ["c"]),
    ]
    assert sections([]) == []
