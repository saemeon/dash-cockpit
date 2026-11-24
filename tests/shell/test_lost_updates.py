"""No lost updates: the state writers send ``dash.Patch`` updates of the nodes they change, so two writes from one state both stay; walks over the state end on a cycle."""

import json

import pytest
from shell_helpers import Browser, applied, dispatch, ids_in, item, load_example, pid

import dash_cockpit
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell import page


@pytest.fixture(scope="module")
def two():
    module = load_example("two_series")
    return module.app, module.START


def _sync(app, state, node, key, value):
    control = cid(node, "control", key)
    response = dispatch(
        app,
        Browser(app).by_input("control"),
        [[item(control, "value", value)]],
        [item("ck-state", "data", state), item("ck-rev", "data", 0)],
        [item("ck-state", "data", out=True), item("ck-rev", "data", out=True)],
        [pid(control) + ".value"],
    )
    return response["ck-state"]["data"]


def _values(state, node):
    return next(n for n in state["nodes"] if n["id"] == node)["values"]


def test_two_writes_from_one_state_both_stay(two):
    app, start = two
    # two controls change at once; each callback reads the same stored state
    first = _sync(app, start, "walk-1", "seed", 5)
    second = _sync(app, start, "walk-3", "seed", 9)
    for one, other in ((first, second), (second, first)):
        held = applied(applied(start, one), other)
        assert _values(held, "walk-1")["seed"] == 5
        assert _values(held, "walk-3")["seed"] == 9


def test_two_keys_of_one_node_both_stay(two):
    app, start = two
    first = _sync(app, start, "walk-1", "seed", 5)
    second = _sync(app, start, "walk-1", "months", 24)
    held = applied(applied(start, first), second)
    assert _values(held, "walk-1") == {"seed": 5, "months": 24}


def test_a_writer_sends_a_patch(two):
    app, start = two
    found = _sync(app, start, "walk-1", "seed", 5)
    assert "__dash_patch_update" in found
    assert [op["location"] for op in found["operations"]] == [
        ["nodes", 0, "values", "seed"]
    ]


CYCLE = {
    "id": "b",
    "title": "B",
    "groups": {"g": {"label": "G"}},
    "views": {"v": {"label": "V", "run": lambda values, context: []}},
}


def test_a_parent_cycle_draws_each_node_once():
    # b-1 and b-2 name each other as parent: a state a link cannot hold, but an
    # on_event or a store edit could write
    state = {
        "v": 1,
        "nodes": [
            {"id": "b-1", "backend": "b", "group": "g", "values": {}},
            {"id": "b-2", "backend": "b", "group": "g", "parent": "b-3", "values": {}},
            {"id": "b-3", "backend": "b", "group": "g", "parent": "b-2", "values": {}},
            {"id": "b-4", "backend": "b", "view": "v", "parent": "b-3", "values": {}},
        ],
    }
    backends = {"b": dash_cockpit.as_backend(CYCLE)}
    drawn = json.loads(
        json.dumps(
            page.group_body(state, "b-2", backends),
            default=lambda o: o.to_plotly_json(),
        )
    )
    assert [i["node"] for i in ids_in(drawn, "tile")] == ["b-4"]


def test_a_superseded_change_is_written_by_the_next(two):
    # Dash drops the answer of a callback once a newer call of it is sent: the first
    # change (walk-1's seed, drawn as 5) arrives only in the second call, not triggered
    app, start = two
    first, second = cid("walk-1", "control", "seed"), cid("walk-3", "control", "seed")
    response = dispatch(
        app,
        Browser(app).by_input("control"),
        [[item(first, "value", 5), item(second, "value", 9)]],
        [item("ck-state", "data", start), item("ck-rev", "data", 0)],
        [item("ck-state", "data", out=True), item("ck-rev", "data", out=True)],
        [pid(second) + ".value"],
    )
    held = applied(start, response["ck-state"]["data"])
    assert _values(held, "walk-1")["seed"] == 5
    assert _values(held, "walk-3")["seed"] == 9


def test_controls_drawn_as_the_store_holds_write_nothing(two):
    app, start = two
    # walk-1's seed drawn at its default (1), walk-3's at its own (2): nothing changed
    first, second = cid("walk-1", "control", "seed"), cid("walk-3", "control", "seed")
    response = dispatch(
        app,
        Browser(app).by_input("control"),
        [[item(first, "value", 1), item(second, "value", 2)]],
        [item("ck-state", "data", start), item("ck-rev", "data", 0)],
        [item("ck-state", "data", out=True), item("ck-rev", "data", out=True)],
        [pid(second) + ".value"],
    )
    assert response == {}
