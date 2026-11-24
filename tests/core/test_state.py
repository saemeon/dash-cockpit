"""The state: chains, resolve (nearest wins), run_node (failures become notes), ids."""

import dataclasses
import logging

from dash_cockpit.core.backend import check_backend
from dash_cockpit.core.state import (
    MAX_DEPTH,
    chain,
    children,
    handle_event,
    inherited,
    new_id,
    pages,
    resolve,
    run_node,
    set_values,
    span,
    start_state,
    write,
)
from dash_cockpit.core.theme import theme


def test_nearest_wins(state, backends):
    values, notes = resolve(state, "walk-4", backends)
    assert (
        values == {"seed": 2, "months": 60, "trend": 0.2, "noise": 1.0, "bins": 30}
        and notes == []
    )
    assert resolve(state, "walk-2", backends)[0] == {
        "seed": 1,
        "months": 60,
        "trend": 0.2,
        "noise": 1.0,
        "log": False,
    }
    # a change at the root reaches both series; walk-3 overrides only the seed
    changed = set_values(state, "walk-1", {"noise": 2.5})
    assert (
        resolve(changed, "walk-4", backends)[0]["noise"] == 2.5
        and resolve(changed, "walk-2", backends)[0]["noise"] == 2.5
    )
    assert state["nodes"][0]["values"]["noise"] == 1.0  # set_values copies


def test_a_tile_without_a_group_runs_on_the_defaults(state, backends):
    assert resolve(state, "walk-5", backends) == (
        {"seed": 1, "months": 60, "trend": 0.2, "noise": 1.0},
        [],
    )


def test_unknown_keys_are_kept_but_never_resolved(state, backends):
    state["nodes"][1]["values"]["colour"] = "red"
    assert "colour" not in resolve(state, "walk-2", backends)[0]
    assert state["nodes"][1]["values"]["colour"] == "red"


def test_values_are_coerced_with_notes(state, backends):
    state["nodes"][0]["values"]["months"] = 999
    values, notes = resolve(state, "walk-2", backends)
    assert values["months"] == 240 and notes == ["Months: at most 240"]


def test_cut_chains(state, backends):
    state["nodes"][2]["parent"] = "walk-2"  # a tile as parent
    nodes, notes = chain(state, "walk-4")
    assert [n["id"] for n in nodes] == ["walk-3", "walk-4"] and "not a group" in notes[
        0
    ]
    state["nodes"][2]["parent"] = "nowhere"
    assert "not found" in chain(state, "walk-4")[1][0]
    # a cycle between two groups
    state["nodes"][0]["parent"] = "walk-3"
    state["nodes"][2]["parent"] = "walk-1"
    nodes, notes = chain(state, "walk-4")
    assert len(nodes) == 3 and "cycle" in notes[0]
    assert resolve(state, "walk-4", backends)[0]["bins"] == 30


def test_depth_is_limited(backends):
    nodes = [
        {
            "id": f"walk-{i}",
            "backend": "walk",
            "group": "series",
            "values": {},
            **({"parent": f"walk-{i - 1}"} if i else {}),
        }
        for i in range(20)
    ]
    nodes.append(
        {
            "id": "tile",
            "backend": "walk",
            "view": "summary",
            "parent": "walk-19",
            "values": {},
        }
    )
    found, notes = chain({"v": 1, "nodes": nodes}, "tile")
    assert len(found) == MAX_DEPTH + 1 and "deeper" in notes[0]


def test_a_group_of_another_backend_is_skipped(state, backends):
    state["nodes"].append(
        {"id": "other-1", "backend": "other", "group": "g", "values": {"seed": 7}}
    )
    state["nodes"][0]["parent"] = "other-1"
    values, notes = resolve(state, "walk-2", backends)
    assert values["seed"] == 1 and "another backend" in notes[0]


def test_run_node_turns_failures_into_notes(state, backends, caplog):
    state["nodes"].append(
        {"id": "walk-6", "backend": "walk", "view": "broken", "values": {}}
    )
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        elements = run_node(state, "walk-6", backends)
    assert elements[0]["kind"] == "note" and "secret" not in elements[0]["data"]
    assert "secret detail" in caplog.text and "node=walk-6" in caplog.text
    state["nodes"].append(
        {"id": "gone-1", "backend": "gone", "view": "x", "values": {}}
    )
    assert run_node(state, "gone-1", backends)[0]["kind"] == "note"
    state["nodes"].append(
        {"id": "walk-7", "backend": "walk", "view": "nope", "values": {}}
    )
    assert run_node(state, "walk-7", backends)[0]["kind"] == "note"
    assert run_node(state, "nobody", backends)[0]["kind"] == "note"
    assert run_node(state, "walk-2", backends)[0]["kind"] == "text"


def test_run_node_appends_resolve_notes(state, backends):
    state["nodes"][3]["values"]["bins"] = 1
    elements = run_node(state, "walk-4", backends)
    assert elements[-1] == {"kind": "note", "data": "Bins: at least 5"}


def test_inherited_keys_offer_own(state, backends):
    assert [c.key for c in inherited(state, "walk-4", backends)] == [
        "seed",
        "months",
        "trend",
        "noise",
    ]
    assert (
        inherited(state, "walk-3", backends) == []
    )  # the same group kind: its own keys
    assert inherited(state, "walk-5", backends) == []


def test_ownable_limits_own_and_write(state, backends):
    walk = backends["walk"]
    growth = dataclasses.replace(walk.views["growth"], ownable=("months",))
    limited = {
        **backends,
        "walk": dataclasses.replace(walk, views={**walk.views, "growth": growth}),
    }
    assert [c.key for c in inherited(state, "walk-4", limited)] == ["months"]
    # a held key the view may not own is written into the group that declares it
    held = set_values(state, "walk-4", {"months": 24, "seed": 5})
    nodes = {
        n["id"]: n["values"]
        for n in write(held, "walk-4", {"months": 36, "seed": 6}, limited)[0]["nodes"]
    }
    assert (
        nodes["walk-4"]["months"] == 36
        and nodes["walk-4"]["seed"] == 5
        and nodes["walk-3"]["seed"] == 6
    )


def test_ids_and_start(backends):
    state = start_state({"walk": backends["walk"]})
    assert [n["id"] for n in state["nodes"]] == [
        "walk-1",
        "walk-2",
        "walk-3",
        "walk-4",
        "walk-5",
    ]
    assert [n["id"] for n in pages(state)] == ["walk-1"] and len(
        children(state, "walk-1")
    ) == 4
    assert new_id(state, "walk") == "walk-6"
    assert new_id({"v": 1, "nodes": []}, "x" * 32) == "x" * 30 + "-1"
    assert check_backend(backends["other"]) == []


def test_write_goes_to_the_nearest_declaring_node(state, backends):
    changed, notes = write(
        state,
        "walk-4",
        {"months": 24, "seed": 9, "bins": 99, "colour": "red"},
        backends,
    )
    nodes = {n["id"]: n["values"] for n in changed["nodes"]}
    # months: walk-3 declares it (a series group) and is nearer than walk-1
    assert nodes["walk-3"] == {"seed": 9, "months": 24} and nodes["walk-4"] == {
        "bins": 60
    }
    assert nodes["walk-1"] == state["nodes"][0]["values"]
    assert "Bins: at most 60" in notes and any("'colour'" in n for n in notes)
    # a tile that holds an inherited key ("Own") takes it itself
    owned = set_values(state, "walk-2", {"seed": 5})
    assert {
        n["id"]: n["values"]
        for n in write(owned, "walk-2", {"seed": 6}, backends)[0]["nodes"]
    }["walk-2"]["seed"] == 6


def test_handle_event_calls_the_hook_and_writes(backends):
    from dash_cockpit.core.backend import as_backend

    def clicked(values, event, context):
        return {"months": event["data"]["points"][0]["x"], "log": True}

    def broken(values, event, context):
        raise ValueError("no")

    walk = as_backend({
        "id": "walk",
        "groups": {"series": {"label": "S", "controls": [{"key": "months", "label": "M", "kind": "slider", "min": 12, "max": 240, "step": 12}]}},
        "views": {
            "line": {"label": "L", "run": lambda v, c: [], "on_event": clicked, "controls": [{"key": "log", "label": "Log", "kind": "switch"}]},
            "bad": {"label": "B", "run": lambda v, c: [], "on_event": broken},
            "plain": {"label": "P", "run": lambda v, c: []},
        },
    })  # fmt: skip
    state = {"v": 1, "nodes": [
        {"id": "walk-1", "backend": "walk", "group": "series", "values": {}},
        {"id": "walk-2", "backend": "walk", "view": "line", "parent": "walk-1", "values": {}},
        {"id": "walk-3", "backend": "walk", "view": "bad", "parent": "walk-1", "values": {}},
        {"id": "walk-4", "backend": "walk", "view": "plain", "parent": "walk-1", "values": {}},
    ]}  # fmt: skip
    event = {"type": "click", "source": "line", "data": {"points": [{"x": 36}]}}
    changed, notes = handle_event(state, "walk-2", event, {"walk": walk})
    assert (
        changed["nodes"][0]["values"] == {"months": 36}
        and changed["nodes"][1]["values"] == {"log": True}
        and notes == []
    )
    assert handle_event(state, "walk-3", event, {"walk": walk})[0] == state
    assert handle_event(state, "walk-4", event, {"walk": walk}) == (state, [])


def test_span_of_the_view_and_over_it_the_node(state, backends):
    wide = dataclasses.replace(
        backends["walk"],
        views={
            **backends["walk"].views,
            "line": dataclasses.replace(backends["walk"].views["line"], span="full"),
        },
    )
    found = {**backends, "walk": wide}
    nodes = {n["id"]: n for n in state["nodes"]}
    assert span(nodes["walk-2"], found) == "full" and span(nodes["walk-4"], found) == 1
    assert span({**nodes["walk-2"], "span": 2}, found) == 2
    # an invalid node span, a group, an unknown backend: the view's, or 1
    assert span({**nodes["walk-2"], "span": 5}, found) == "full"
    assert (
        span(nodes["walk-1"], found) == 1
        and span({**nodes["walk-2"], "backend": "gone"}, found) == 1
    )


def test_run_node_passes_the_span_and_width_in_the_context(state, backends):
    seen = []

    def spy(values, context):
        seen.append(dict(context))
        return []

    walk = backends["walk"]
    views = {
        k: dataclasses.replace(v, run=spy, export=spy) for k, v in walk.views.items()
    }
    views["line"] = dataclasses.replace(views["line"], span=2)
    found = {**backends, "walk": dataclasses.replace(walk, views=views)}
    run_node(state, "walk-2", found)
    run_node(state, "walk-4", found, width_px=650)
    state["nodes"][1]["span"] = "full"
    run_node(state, "walk-2", found, export=True, width_px=1200)
    light = theme()
    assert seen == [
        {
            "node": "walk-2",
            "span": 2,
            "width_px": None,
            "theme": light,
            "reference": None,
        },
        {
            "node": "walk-4",
            "span": 1,
            "width_px": 650,
            "theme": light,
            "reference": None,
        },
        {
            "node": "walk-2",
            "span": "full",
            "width_px": 1200,
            "theme": light,
            "reference": None,
        },
    ]


def test_a_failing_view_note_carries_its_traceback_as_detail(state, backends):
    state["nodes"].append(
        {"id": "walk-6", "backend": "walk", "view": "broken", "values": {}}
    )
    (element,) = run_node(state, "walk-6", backends)
    assert "secret" not in element["data"]
    assert element["detail"].startswith("Traceback (most recent call last):")
    assert "secret detail" in element["detail"]
