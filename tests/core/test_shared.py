"""A group's shared step: ``Group.prepare`` once per group and values, its result in every tile's ``context["shared"]``."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from dash_cockpit.core.backend import as_backend, check_backend
from dash_cockpit.core.shared import Memo
from dash_cockpit.core.state import (
    prepare,
    prepared_group,
    run_node,
    set_values,
    shared_key,
)

CALLS: list[dict] = []


def _prepare(values, context):
    CALLS.append(dict(values))
    time.sleep(0.05)  # long enough for the parallel tiles to meet
    return {"total": values["n"] * 10, "node": context["node"]}


def _echo(values, context):
    return [{"kind": "text", "data": repr(context.get("shared"))}]


def _make(prepare_fn=_prepare):
    return as_backend(
        {
            "id": "b",
            "title": "B",
            "groups": {
                "g": {
                    "label": "G",
                    "controls": [
                        {
                            "key": "n",
                            "label": "N",
                            "kind": "number",
                            "default": 1,
                            "step": 1,
                        }
                    ],
                    "prepare": prepare_fn,
                },
                "plain": {
                    "label": "Plain",
                    "controls": [
                        {"key": "m", "label": "M", "kind": "number", "default": 0}
                    ],
                },
            },
            "views": {"v": {"label": "V", "run": _echo}},
        }
    )


def _state():
    tiles = [
        {"id": f"b-{i}", "backend": "b", "view": "v", "parent": "b-1", "values": {}}
        for i in range(2, 6)
    ]
    return {
        "v": 1,
        "nodes": [{"id": "b-1", "backend": "b", "group": "g", "values": {}}, *tiles],
    }


@pytest.fixture(autouse=True)
def _clear():
    CALLS.clear()


def test_four_tiles_cause_one_prepare_call():
    backends, state, memo = {"b": _make()}, _state(), Memo()
    found = [run_node(state, f"b-{i}", backends, memo=memo) for i in range(2, 6)]
    assert len(CALLS) == 1
    assert all(
        f == [{"kind": "text", "data": "{'total': 10, 'node': 'b-1'}"}] for f in found
    )


def test_tiles_in_parallel_wait_for_one_prepare_call():
    backends, state, memo = {"b": _make()}, _state(), Memo()
    with ThreadPoolExecutor(4) as pool:
        found = list(
            pool.map(
                lambda i: run_node(state, f"b-{i}", backends, memo=memo), range(2, 6)
            )
        )
    assert len(CALLS) == 1 and len({repr(f) for f in found}) == 1


def test_new_values_prepare_again_and_a_tile_owning_a_key_keeps_the_groups_result():
    backends, memo = {"b": _make()}, Memo()
    state = _state()
    run_node(state, "b-2", backends, memo=memo)
    changed = set_values(state, "b-1", {"n": 2})
    assert (
        run_node(changed, "b-3", backends, memo=memo)[0]["data"]
        == "{'total': 20, 'node': 'b-1'}"
    )
    assert len(CALLS) == 2
    # back to the first values: kept
    run_node(state, "b-4", backends, memo=memo)
    assert len(CALLS) == 2
    # the key of a tile's shared step follows the group's values
    assert shared_key(state, "b-2", backends) != shared_key(changed, "b-2", backends)
    assert shared_key(state, "b-2", backends) == shared_key(state, "b-5", backends)


def test_without_a_memo_each_run_prepares():
    backends, state = {"b": _make()}, _state()
    run_node(state, "b-2", backends)
    run_node(state, "b-3", backends)
    assert len(CALLS) == 2


def test_the_nearest_group_with_a_prepare_and_none_without():
    backends = {"b": _make()}
    state = _state()
    # a group without prepare between: the tile still gets the outer group's result
    state["nodes"].append(
        {"id": "b-6", "backend": "b", "group": "plain", "parent": "b-1", "values": {}}
    )
    state["nodes"].append(
        {"id": "b-7", "backend": "b", "view": "v", "parent": "b-6", "values": {}}
    )
    # a nested group with a prepare: its own, from its own values
    state["nodes"].append(
        {"id": "b-8", "backend": "b", "group": "g", "parent": "b-1", "values": {"n": 3}}
    )
    state["nodes"].append(
        {"id": "b-9", "backend": "b", "view": "v", "parent": "b-8", "values": {}}
    )
    state["nodes"].append({"id": "b-10", "backend": "b", "view": "v", "values": {}})
    assert prepared_group(state, "b-7", backends)["id"] == "b-1"
    assert prepared_group(state, "b-9", backends)["id"] == "b-8"
    assert run_node(state, "b-9", backends)[0]["data"] == "{'total': 30, 'node': 'b-8'}"
    # a loose tile: no shared step, no key in its context
    assert (
        prepared_group(state, "b-10", backends) is None
        and shared_key(state, "b-10", backends) is None
    )
    assert run_node(state, "b-10", backends)[0]["data"] == "None"


def test_a_failing_prepare_gives_each_tile_a_note_and_is_logged_once(caplog):
    def broken(values, context):
        CALLS.append(values)
        time.sleep(0.05)  # long enough for the parallel tiles to meet
        raise RuntimeError("secret detail")

    backends, state, memo = {"b": _make(broken)}, _state(), Memo()
    with (
        caplog.at_level(logging.ERROR, logger="dash_cockpit"),
        ThreadPoolExecutor(4) as pool,
    ):
        found = list(
            pool.map(
                lambda i: run_node(state, f"b-{i}", backends, memo=memo), range(2, 6)
            )
        )
    assert (
        len(CALLS) == 1
        and len([r for r in caplog.records if "prepare failed" in r.message]) == 1
    )
    # the failure is not kept: a later run prepares again
    run_node(state, "b-2", backends, memo=memo)
    assert len(CALLS) == 2
    assert all(
        [{k: v for k, v in e.items() if k != "detail"} for e in f]
        == [{"kind": "note", "data": "G: the shared step failed (see the log)."}]
        for f in found
    )
    # the note carries the traceback of the failed shared step
    assert all("Traceback" in f[0]["detail"] for f in found)
    assert "secret" not in repr([[e["data"] for e in f] for f in found])
    assert prepare(state, "b-1", backends)[0] is False
    assert prepare(state, "b-2", backends) == (False, None)  # a tile: no shared step


def test_the_memo_is_bounded_and_computes_once_under_threads():
    memo, calls = Memo(size=2), []
    for key in "abc":
        memo.get(key, lambda k=key: calls.append(k) or k)
    assert len(memo) == 2 and calls == ["a", "b", "c"]
    memo.get("a", lambda: calls.append("a again"))
    assert calls[-1] == "a again"  # dropped, computed again
    gate, counted = threading.Event(), []

    def slow():
        counted.append(1)
        gate.wait(1)
        return 42

    with ThreadPoolExecutor(8) as pool:
        futures = [pool.submit(memo.get, "x", slow) for _ in range(8)]
        time.sleep(0.05)
        gate.set()
        assert {f.result() for f in futures} == {42}
    assert counted == [1]


def test_a_compute_that_raises_keeps_nothing():
    memo = Memo()
    with pytest.raises(ValueError):
        memo.get("k", lambda: (_ for _ in ()).throw(ValueError("x")))
    assert memo.get("k", lambda: 1) == 1


def test_check_backend_runs_the_prepare_and_passes_its_result():
    def needs(values, context):
        return [{"kind": "text", "data": str(context["shared"]["total"])}]

    backend = as_backend(
        {
            "id": "b",
            "groups": {
                "g": {
                    "label": "G",
                    "controls": [
                        {"key": "n", "label": "N", "kind": "number", "default": 1}
                    ],
                    "prepare": _prepare,
                }
            },
            "views": {"v": {"label": "V", "run": needs}},
        }
    )
    assert check_backend(backend) == []

    def broken(values, context):
        raise RuntimeError("no")

    problems = check_backend(
        as_backend(
            {
                "id": "b",
                "groups": {"g": {"label": "G", "prepare": broken}},
                "views": {"v": {"label": "V", "run": _echo}},
            }
        )
    )
    assert problems == ["group 'g': prepare raised RuntimeError: no"]
    with pytest.raises(ValueError, match="prepare"):
        as_backend(
            {"id": "b", "groups": {"g": {"label": "G", "prepare": 3}}, "views": {}}
        )


def _reading(reads):
    return as_backend(
        {
            "id": "b",
            "title": "B",
            "groups": {
                "g": {
                    "label": "G",
                    "controls": [
                        {
                            "key": "n",
                            "label": "N",
                            "kind": "number",
                            "default": 1,
                            "step": 1,
                        },
                        {
                            "key": "colour",
                            "label": "C",
                            "kind": "select",
                            "options": ["red", "blue"],
                        },
                    ],
                    "prepare": _prepare,
                    "reads": reads,
                }
            },
            "views": {"v": {"label": "V", "run": _echo}},
        }
    )


def test_a_change_of_a_key_the_group_does_not_read_prepares_nothing():
    backends, memo, state = {"b": _reading(["n"])}, Memo(), _state()
    run_node(state, "b-2", backends, memo=memo)
    assert CALLS == [{"n": 1}]  # prepare gets only the keys it reads
    recoloured = set_values(state, "b-1", {"colour": "blue"})
    assert shared_key(recoloured, "b-2", backends) == shared_key(state, "b-2", backends)
    run_node(recoloured, "b-3", backends, memo=memo)
    assert len(CALLS) == 1
    run_node(set_values(state, "b-1", {"n": 2}), "b-3", backends, memo=memo)
    assert CALLS[-1] == {"n": 2} and len(CALLS) == 2


def test_without_reads_every_key_counts():
    backends, state = {"b": _reading(None)}, _state()
    assert shared_key(
        set_values(state, "b-1", {"colour": "blue"}), "b-2", backends
    ) != shared_key(state, "b-2", backends)


def test_reads_is_checked():
    with pytest.raises(ValueError, match="'reads' is a list of keys"):
        _reading("n")
    assert check_backend(_reading(["n", "nope"])) == [
        "group 'g': 'reads' names keys no group declares: ['nope']"
    ]
