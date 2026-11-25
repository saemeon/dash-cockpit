"""The presets dialog in the shell, driven through Dash's update endpoint: open, save, load (the state replaced, ``ck-rev`` raised), delete."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shell_helpers import applied, dispatch, item, key_of, load_example, to_json

import dash_cockpit
from dash_cockpit import presets
from dash_cockpit.presets import actions, ui


def _app(store):
    example = load_example("backend")
    return dash_cockpit.build(example.BACKEND, title="T", presets=presets.plugin(store))


def _hydrate(app):
    key = key_of(app, "..ck-state.data...ck-url.pathname")
    outputs = [
        item("ck-state", "data", out=True),
        item("ck-url", "pathname", out=True),
        item("ck-notes", "children", out=True),
    ]
    return dispatch(
        app,
        key,
        [item("ck-url", "search", "")],
        [item("ck-state", "data", None)],
        outputs,
        ["ck-url.search"],
    )["ck-state"]["data"]


def _open(app):
    outputs = [
        item(ui.MODAL, "opened", out=True),
        item(ui.LIST, "data", out=True),
        item(ui.LIST, "value", out=True),
        item(ui.DESTINATION, "children", out=True),
        item(ui.SAVE, "disabled", out=True),
        item(ui.STATUS, "children", out=True),
    ]
    return dispatch(
        app,
        key_of(app, f"{ui.MODAL}.opened...{ui.LIST}.data"),
        [item(ui.BUTTON, "n_clicks", 1)],
        [],
        outputs,
        [f"{ui.BUTTON}.n_clicks"],
    )


def _save(app, name, state):
    outputs = [
        item(ui.LIST, "data", out=True),
        item(ui.LIST, "value", out=True),
        item(ui.NAME, "value", out=True),
        item(ui.STATUS, "children", out=True),
    ]
    key = next(
        k
        for k, v in app.callback_map.items()
        if any(i["id"] == ui.SAVE for i in v["inputs"])
    )
    return dispatch(
        app,
        key,
        [item(ui.SAVE, "n_clicks", 1)],
        [item(ui.NAME, "value", name), item("ck-state", "data", state)],
        outputs,
        [f"{ui.SAVE}.n_clicks"],
    )


def _load(app, chosen, rev=4, held=None):
    outputs = [
        item("ck-state", "data", out=True),
        item("ck-rev", "data", out=True),
        item(ui.MODAL, "opened", out=True),
        item(ui.STATUS, "children", out=True),
        item("ck-notes", "children", out=True),
        item("ck-landing", "data", out=True),
    ]
    key = next(
        k
        for k, v in app.callback_map.items()
        if any(i["id"] == ui.LOAD for i in v["inputs"])
    )
    return dispatch(
        app,
        key,
        [item(ui.LOAD, "n_clicks", 1)],
        [
            item(ui.LIST, "value", chosen),
            item("ck-rev", "data", rev),
            item("ck-state", "data", held),
        ],
        outputs,
        [f"{ui.LOAD}.n_clicks"],
    )


def _delete(app, chosen):
    outputs = [
        item(ui.LIST, "data", out=True),
        item(ui.LIST, "value", out=True),
        item(ui.STATUS, "children", out=True),
    ]
    key = next(
        k
        for k, v in app.callback_map.items()
        if any(i["id"] == ui.DELETE for i in v["inputs"])
    )
    return dispatch(
        app,
        key,
        [item(ui.DELETE, "n_clicks", 1)],
        [item(ui.LIST, "value", chosen)],
        outputs,
        [f"{ui.DELETE}.n_clicks"],
    )


def _choose(app, chosen):
    outputs = [
        item(ui.LOAD, "disabled", out=True),
        item(ui.DELETE, "disabled", out=True),
    ]
    return dispatch(
        app,
        key_of(app, f"{ui.LOAD}.disabled...{ui.DELETE}.disabled"),
        [item(ui.LIST, "value", chosen)],
        [],
        outputs,
        [f"{ui.LIST}.value"],
    )


def test_the_dialog_is_drawn_only_with_presets():
    example = load_example("backend")
    plain = json.dumps(to_json(dash_cockpit.build(example.BACKEND, title="T").layout))
    assert ui.BUTTON not in plain and ui.MODAL not in plain
    drawn = json.dumps(to_json(_app(presets.MemoryStore()).layout))
    assert f'"id": "{ui.BUTTON}"' in drawn and f'"id": "{ui.MODAL}"' in drawn


def test_build_refuses_a_bare_store():
    example = load_example("backend")
    with pytest.raises(ValueError, match=r"presets\.plugin"):
        dash_cockpit.build(example.BACKEND, title="T", presets=presets.MemoryStore())
    with pytest.raises(TypeError, match="not a preset store"):
        presets.plugin(object())


def test_save_load_delete_round_trip(tmp_path, monkeypatch):
    monkeypatch.delenv("COCKPIT_USER", raising=False)
    store = presets.FileStore(tmp_path)
    app = _app(store)
    state = _hydrate(app)
    opened = _open(app)
    assert opened[ui.MODAL]["opened"] is True and opened[ui.LIST]["data"] == []
    assert (
        opened[ui.SAVE]["disabled"] is False
        and opened[ui.DESTINATION]["children"] == "Saves ungrouped."
    )

    changed = json.loads(json.dumps(state))
    changed["nodes"][0]["values"]["seed"] = 42
    saved = _save(app, "Seed 42", changed)
    chosen = actions.value("", "Seed 42")
    assert saved[ui.LIST] == {
        "data": [{"value": chosen, "label": "Seed 42"}],
        "value": chosen,
    }
    assert (
        saved[ui.STATUS]["children"] == "Saved: Seed 42"
        and saved[ui.NAME]["value"] == ""
    )
    assert store.keys() == [("", "Seed 42")]
    assert _choose(app, chosen) == {
        ui.LOAD: {"disabled": False},
        ui.DELETE: {"disabled": False},
    }

    loaded = _load(app, chosen)
    assert loaded["ck-state"]["data"]["nodes"][0]["values"]["seed"] == 42
    # over a state with the same nodes: a patch of what differs, the preset once applied
    start = _hydrate(app)
    patched = _load(app, chosen, held=start)["ck-state"]["data"]
    assert "__dash_patch_update" in patched
    assert applied(start, patched) == loaded["ck-state"]["data"]
    assert loaded["ck-rev"]["data"] == 5 and loaded[ui.MODAL]["opened"] is False
    assert (
        loaded["ck-notes"]["children"] == ""
        and loaded[ui.STATUS]["children"] == "Loaded: Seed 42"
    )

    deleted = _delete(app, chosen)
    assert (
        deleted[ui.LIST] == {"data": [], "value": None}
        and deleted[ui.STATUS]["children"] == "Deleted: Seed 42"
    )
    assert store.keys() == []


def test_refusals_leave_the_state_alone():
    app = _app(presets.MemoryStore())
    state = _hydrate(app)
    assert _save(app, " ", state) == {ui.STATUS: {"children": "Enter a name."}}
    assert _load(app, None) == {ui.STATUS: {"children": "Choose a preset."}}
    assert _load(app, actions.value("", "ghost")) == {
        ui.STATUS: {"children": "No preset ghost."}
    }
    assert _choose(app, None) == {
        ui.LOAD: {"disabled": True},
        ui.DELETE: {"disabled": True},
    }


def test_a_store_that_raises_shows_a_message():
    from test_actions import Broken

    app = _app(Broken())
    state = _hydrate(app)
    opened = _open(app)
    assert opened[ui.MODAL]["opened"] and opened[ui.LIST]["data"] == []
    assert opened[ui.SAVE]["disabled"] and "could not" in opened[ui.STATUS]["children"]
    chosen = actions.value("", "A")
    assert "could not" in _save(app, "A", state)[ui.STATUS]["children"]
    assert "could not" in _load(app, chosen)[ui.STATUS]["children"]
    assert "could not" in _delete(app, chosen)[ui.STATUS]["children"]
    assert _choose(app, chosen) == {
        ui.LOAD: {"disabled": False},
        ui.DELETE: {"disabled": True},
    }


def test_loading_a_preset_with_a_landing_sends_it_to_the_shell():
    from dash_cockpit.core.backend import as_backend
    from dash_cockpit.core.saved import write_preset

    store = presets.MemoryStore()
    app = _app(store)
    state = _hydrate(app)
    tile = next(n["id"] for n in state["nodes"] if "view" in n)
    example = load_example("backend")
    store.put(
        write_preset(
            state,
            {"walk": as_backend(example.BACKEND)},
            group="",
            name="Landing",
            page="detail",
            focus=tile,
        )
    )
    loaded = _load(app, actions.value("", "Landing"), rev=4, held=state)
    assert loaded["ck-landing"]["data"] == {"page": "/detail", "focus": tile, "n": 5}
    # a preset without one leaves the landing alone
    store.put(
        write_preset(
            state, {"walk": as_backend(example.BACKEND)}, group="", name="Plain"
        )
    )
    plain = _load(app, actions.value("", "Plain"), rev=4, held=state)
    assert "ck-landing" not in plain
