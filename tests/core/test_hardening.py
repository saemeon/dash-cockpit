"""Regression tests of the hardening review (2026-11-23): crafted links, malformed states, pinned fallbacks, the shared step's memo, contract violations."""

import base64
import json
import logging
import threading
import time

import pytest

from dash_cockpit.core import saved
from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.controls import Control, coerce_one
from dash_cockpit.core.shared import Memo
from dash_cockpit.core.state import (
    handle_event,
    on_page,
    prepare,
    resolve,
    run_node,
)

HUGE = 10**400


def _search(obj: object) -> str:
    raw = json.dumps(obj).encode()
    return "?s=" + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _echo(values, context):
    return [{"kind": "text", "data": repr(sorted(values.items()))}]


RANGED = as_backend(
    {
        "id": "r",
        "title": "R",
        "groups": {
            "g": {
                "label": "G",
                "controls": [
                    {"key": "seed", "label": "Seed", "kind": "number", "default": 1},
                    {
                        "key": "span",
                        "label": "Span",
                        "kind": "range",
                        "default": [0, 10],
                        "min": 0,
                        "max": 100,
                    },
                ],
            }
        },
        "views": {"v": {"label": "V", "run": _echo}},
    }
)


# ---------------------------------------------------------------- 1: overflow


def test_a_huge_number_gives_the_default_and_a_note():
    number = Control(key="n", label="N", kind="number", default=1)
    span = Control(key="s", label="S", kind="range", default=[0, 10], min=0, max=100)
    value, note = coerce_one(number, HUGE)
    assert value == 1 and "is not a number" in note
    value, note = coerce_one(span, [HUGE, 1])
    assert value == [0, 10] and note


def test_a_link_with_a_huge_number_resolves_to_the_defaults():
    link = {
        "v": 1,
        "nodes": [
            {"id": "r-1", "backend": "r", "group": "g", "values": {"seed": HUGE}},
            {
                "id": "r-2",
                "backend": "r",
                "view": "v",
                "parent": "r-1",
                "values": {"span": [HUGE, 1]},
            },
        ],
    }
    state, _, notes = saved.decode_link(_search(link))
    # the reader drops an integer beyond 2**53 (a browser cannot hold it exactly)
    assert "seed" not in state["nodes"][0]["values"] and notes
    values, _ = resolve(state, "r-2", {"r": RANGED})
    assert values == {"seed": 1, "span": [0, 10]}


def test_the_reader_keeps_integers_up_to_two_to_the_53():
    link = {
        "v": 1,
        "nodes": [
            {"id": "r-1", "backend": "r", "group": "g", "values": {"seed": 2**53}}
        ],
    }
    state, _, _ = saved.decode_link(_search(link))
    assert state["nodes"][0]["values"] == {"seed": 2**53}


# ---------------------------------------------------------------- 2: on_page


def test_on_page_ends_on_a_node_that_is_its_own_parent():
    state = {
        "v": 1,
        "nodes": [
            {"id": "x", "backend": "r", "group": "g", "values": {}},
            {"id": "x", "backend": "r", "group": "g", "parent": "x", "values": {}},
        ],
    }
    done: list = []
    worker = threading.Thread(
        target=lambda: done.append(on_page(state, "x")), daemon=True
    )
    worker.start()
    worker.join(2)
    assert done == [["x"]]


# ---------------------------------------------------------------- 3: D8, pinned fallbacks


def _loose_tile(default: int):
    backend = as_backend(
        {
            "id": "f",
            "title": "F",
            "groups": {
                "g": {
                    "label": "G",
                    "controls": [
                        {
                            "key": "seed",
                            "label": "Seed",
                            "kind": "number",
                            "default": default,
                        }
                    ],
                }
            },
            "views": {"v": {"label": "V", "run": _echo}},
        }
    )
    return {"f": backend}


def test_a_pinned_link_keeps_the_group_default_a_loose_tile_reads():
    state = {
        "v": 1,
        "nodes": [{"id": "f-1", "backend": "f", "view": "v", "values": {}}],
    }
    before = _loose_tile(1)
    assert resolve(state, "f-1", before)[0] == {"seed": 1}
    query = saved.encode_link(state, before)
    after = _loose_tile(7)
    read, _, _ = saved.decode_link(query)
    assert resolve(read, "f-1", after)[0]["seed"] == 1
    # a sparse link follows the defaults
    sparse, _, _ = saved.decode_link(
        saved.encode_link(state, before, follow_defaults=True)
    )
    assert resolve(sparse, "f-1", after)[0] == {"seed": 7}


def test_a_preset_pins_the_group_default_too():
    state = {
        "v": 1,
        "nodes": [{"id": "f-1", "backend": "f", "view": "v", "values": {}}],
    }
    pinned = saved.pin(state, _loose_tile(1))
    assert pinned["nodes"][0]["values"] == {"seed": 1}


# ---------------------------------------------------------------- 5: the memo


def _group_backend(prepare_fn):
    return {
        "m": as_backend(
            {
                "id": "m",
                "title": "M",
                "groups": {
                    "g": {
                        "label": "G",
                        "controls": [
                            {"key": "n", "label": "N", "kind": "number", "default": 1}
                        ],
                        "prepare": prepare_fn,
                    }
                },
                "views": {"v": {"label": "V", "run": _echo}},
            }
        )
    }


GROUP_STATE = {
    "v": 1,
    "nodes": [
        {"id": "m-1", "backend": "m", "group": "g", "values": {}},
        {"id": "m-2", "backend": "m", "view": "v", "parent": "m-1", "values": {}},
    ],
}


def test_a_failed_prepare_is_not_kept():
    calls = []

    def flaky(values, context):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("down for a moment")
        return {"ok": True}

    backends, memo = _group_backend(flaky), Memo()
    ok, failed = prepare(GROUP_STATE, "m-1", backends, memo=memo)
    assert not ok and "RuntimeError: down for a moment" in failed
    assert prepare(GROUP_STATE, "m-1", backends, memo=memo) == (True, {"ok": True})
    assert len(calls) == 2


def test_threads_waiting_on_a_failed_compute_get_its_result_without_computing():
    memo, calls = Memo(), []

    def failing():
        calls.append(1)
        time.sleep(0.1)
        return (False, None)

    found = []
    threads = [
        threading.Thread(
            target=lambda: found.append(memo.get("k", failing, keep=lambda r: r[0]))
        )
        for _ in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert found == [(False, None)] * 4 and calls == [1] and len(memo) == 0


def test_a_hanging_prepare_does_not_block_the_other_tiles(caplog):
    release = threading.Event()

    def hangs(values, context):
        release.wait(5)
        return {"late": True}

    backends, memo = _group_backend(hangs), Memo(timeout=0.2)
    owner = threading.Thread(
        target=lambda: prepare(GROUP_STATE, "m-1", backends, memo=memo), daemon=True
    )
    owner.start()
    time.sleep(0.05)
    start = time.monotonic()
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        found = prepare(GROUP_STATE, "m-1", backends, memo=memo)
    assert found == (False, None) and time.monotonic() - start < 2
    assert any("prepare still running" in r.message for r in caplog.records)
    release.set()
    owner.join(2)


def test_a_memo_wait_times_out():
    memo, release = Memo(timeout=0.1), threading.Event()
    owner = threading.Thread(target=lambda: memo.get("k", lambda: release.wait(5)))
    owner.start()
    time.sleep(0.02)
    with pytest.raises(TimeoutError):
        memo.get("k", lambda: "never")
    release.set()
    owner.join(2)


# ---------------------------------------------------------------- 6: version note


def test_resolve_notes_a_node_written_under_another_version():
    backends = _loose_tile(1)
    state = {
        "v": 1,
        "nodes": [{"id": "f-1", "backend": "f", "view": "v", "v": 3, "values": {}}],
    }
    _, notes = resolve(state, "f-1", backends)
    assert notes == ["f-1: written under version 3 of F, now version 1"]
    state["nodes"][0]["v"] = 1
    assert resolve(state, "f-1", backends)[1] == []


# ---------------------------------------------------------------- 7: contract violations


def _contract_backend(run=None, on_event=None):
    view = {"label": "V", "run": run or _echo}
    if on_event is not None:
        view["on_event"] = on_event
    view["controls"] = [{"key": "k", "label": "K", "kind": "number", "default": 1}]
    return {"c": as_backend({"id": "c", "title": "C", "views": {"v": view}})}


TILE = {"v": 1, "nodes": [{"id": "c-1", "backend": "c", "view": "v", "values": {}}]}


def test_a_run_that_returns_no_list_gives_a_note_and_a_log(caplog):
    backends = _contract_backend(run=lambda values, context: {"kind": "text"})
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        found = run_node(TILE, "c-1", backends)
    assert found == [{"kind": "note", "data": "V: returned no elements."}]
    assert any("not a list" in r.message for r in caplog.records)


def test_an_event_hook_that_returns_no_mapping_changes_nothing(caplog):
    backends = _contract_backend(on_event=lambda values, event, context: ["k", 2])
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        state, notes = handle_event(TILE, "c-1", {"type": "click"}, backends)
    assert state is TILE and notes == ["c-1: the event returned no changes"]
    assert any("not a mapping" in r.message for r in caplog.records)


def test_an_event_hook_that_changes_unknown_keys_writes_nothing():
    backends = _contract_backend(on_event=lambda values, event, context: {"zzz": 2})
    state, notes = handle_event(TILE, "c-1", {"type": "click"}, backends)
    assert state == TILE and notes == [
        "c-1: 'zzz' is declared by no node of its chain, dropped"
    ]
