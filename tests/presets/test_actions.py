"""The presets dialog's logic without Dash: list values, save (pinned), load (read with limits), delete, and the messages."""

import json
import logging

import pytest

from dash_cockpit.core.backend import as_backend
from dash_cockpit.core.saved import write_preset
from dash_cockpit.presets import actions
from dash_cockpit.presets.store import FileStore, MemoryStore

WALK = as_backend(
    {
        "id": "walk",
        "title": "Walk",
        "version": 3,
        "groups": {
            "series": {
                "label": "Series",
                "controls": [
                    {"key": "seed", "label": "Seed", "kind": "number", "default": 1},
                    {
                        "key": "months",
                        "label": "Months",
                        "kind": "number",
                        "default": 60,
                    },
                ],
            }
        },
        "views": {"line": {"label": "Line", "run": lambda v, c: []}},
    }
)
BACKENDS = {"walk": WALK}
STATE = {
    "v": 1,
    "nodes": [
        {"id": "walk-1", "backend": "walk", "group": "series", "values": {"seed": 7}},
        {
            "id": "walk-2",
            "backend": "walk",
            "view": "line",
            "parent": "walk-1",
            "values": {},
        },
    ],
}


def test_label_and_value():
    assert actions.label("", "A") == "A"
    assert actions.label("team", "A") == "team / A"
    assert actions.key_of(actions.value("team", "a/b")) == ("team", "a/b")


@pytest.mark.parametrize(
    "bad",
    [None, 3, "", "not json", "[1]", '{"group": 1, "name": "x"}', '{"name": "x"}'],
)
def test_key_of_refuses_what_is_no_value(bad):
    assert actions.key_of(bad) is None


def test_options_list_the_store():
    store = MemoryStore(
        [
            write_preset(STATE, BACKENDS, group="", name="A"),
            write_preset(STATE, BACKENDS, group="t", name="B"),
        ]
    )
    assert actions.options(store) == [
        {"value": '{"group": "", "name": "A"}', "label": "A"},
        {"value": '{"group": "t", "name": "B"}', "label": "t / B"},
    ]


def test_destination(tmp_path):
    assert actions.destination(MemoryStore()) == "Saves ungrouped."
    assert (
        actions.destination(
            FileStore(
                tmp_path,
                writable_groups=lambda: ["user:a"],
                save_group=lambda: "user:a",
            )
        )
        == "Saves to: user:a"
    )
    assert (
        actions.destination(FileStore(tmp_path, writable_groups=list))
        == "You may not save presets here."
    )


def test_save_pins_the_state():
    store = MemoryStore()
    chosen, message = actions.save(store, STATE, BACKENDS, "  Seed seven ")
    assert chosen == actions.value("", "Seed seven")
    assert message == "Saved: Seed seven"
    stored = store.get("", "Seed seven")
    assert stored["kind"] == "preset" and stored["v"] == 1
    # pinned: the default months written, and the backend version
    assert stored["state"]["nodes"][0]["values"] == {"seed": 7, "months": 60}
    assert stored["state"]["nodes"][0]["v"] == 3


@pytest.mark.parametrize(
    ("name", "message"),
    [
        (None, "Enter a name."),
        ("   ", "Enter a name."),
        ("x" * 201, "A name has at most 200 characters."),
    ],
)
def test_save_refuses_a_bad_name(name, message):
    store = MemoryStore()
    assert actions.save(store, STATE, BACKENDS, name) == (None, message)
    assert store.keys() == []


def test_save_refuses_without_a_save_group(tmp_path):
    store = FileStore(tmp_path, writable_groups=list)
    assert actions.save(store, STATE, BACKENDS, "X") == (
        None,
        "You may not save presets here.",
    )


def test_save_without_a_state():
    assert actions.save(MemoryStore(), None, BACKENDS, "X") == (
        None,
        "Nothing to save yet.",
    )


def test_save_over_a_seeded_preset_is_a_message(tmp_path):
    seeded = write_preset(STATE, BACKENDS, group="", name="Shipped")
    store = FileStore(
        tmp_path, seed=[seeded], visible=lambda: [""], writable_groups=lambda: [""]
    )
    chosen, message = actions.save(store, STATE, BACKENDS, "Shipped")
    assert chosen is None and message.startswith("Not saved:") and "seeded" in message


def test_load_reads_the_state():
    store = MemoryStore()
    actions.save(store, STATE, BACKENDS, "X")
    state, message, notes = actions.load(store, actions.value("", "X"))
    assert (message, notes) == ("Loaded: X", [])
    assert [n["id"] for n in state["nodes"]] == ["walk-1", "walk-2"]
    assert state["nodes"][0]["values"]["seed"] == 7


def test_load_messages():
    store = MemoryStore()
    assert actions.load(store, None) == (None, "Choose a preset.", [])
    assert actions.load(store, actions.value("t", "ghost")) == (
        None,
        "No preset t / ghost.",
        [],
    )


class _Junk:
    """A store whose preset is not one (a hand-edited file, say)."""

    def get(self, group, name):
        return {"v": 9, "kind": "preset"}


def test_load_of_a_preset_that_cannot_be_read():
    state, message, _ = actions.load(_Junk(), actions.value("", "X"))
    assert state is None and message.startswith("Preset X could not be read:")


def test_load_keeps_the_notes_of_the_limits():
    raw = write_preset(STATE, BACKENDS, group="", name="X")
    raw["state"]["nodes"].append({"id": "no backend"})
    store = MemoryStore()
    store._presets[("", "X")] = (
        raw  # written past the store's check, as a hand-edited file would be
    )
    state, message, notes = actions.load(store, actions.value("", "X"))
    assert len(state["nodes"]) == 2 and message == "Loaded: X" and len(notes) == 1


def test_delete_and_deletable(tmp_path):
    seeded = write_preset(STATE, BACKENDS, group="", name="Shipped")
    store = FileStore(
        tmp_path, seed=[seeded], visible=lambda: [""], writable_groups=lambda: [""]
    )
    actions.save(store, STATE, BACKENDS, "Mine")
    assert actions.deletable(store, actions.value("", "Mine"))
    assert not actions.deletable(store, actions.value("", "Shipped"))
    assert not actions.deletable(store, None)
    assert actions.delete(store, actions.value("", "Mine")) == (True, "Deleted: Mine")
    assert actions.delete(store, actions.value("", "Mine")) == (
        False,
        "No preset Mine.",
    )
    deleted, message = actions.delete(store, actions.value("", "Shipped"))
    assert not deleted and "seeded" in message
    assert actions.delete(store, "junk") == (False, "Choose a preset.")
    assert json.loads(actions.options(store)[0]["value"]) == {
        "group": "",
        "name": "Shipped",
    }


class Broken(MemoryStore):
    """A store whose every call raises, as a custom store over a lost database might."""

    def _fail(self, *args, **kwargs):
        raise RuntimeError("database gone")

    keys = get = put = remove = save_group = writable = _fail


def test_a_store_that_raises_gives_messages(caplog):
    store, chosen = Broken(), actions.value("", "A")
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        assert actions.options(store) == []
        assert "could not" in actions.destination(store)
        assert not actions.deletable(store, chosen)
        saved, message = actions.save(store, STATE, BACKENDS, "A")
        assert saved is None and "could not be saved" in message
        state, message, _ = actions.load(store, chosen)
        assert state is None and "could not be loaded" in message
        deleted, message = actions.delete(store, chosen)
        assert not deleted and "could not be deleted" in message
        items, where, disabled, status = actions.opened(store)
        assert (
            items == [] and disabled and "could not" in status and "could not" in where
        )
    assert "database gone" in caplog.text and "database gone" not in message


def test_a_file_store_whose_groups_raise_gives_messages(tmp_path, caplog):
    def fail():
        raise RuntimeError("no session")

    store = FileStore(tmp_path, visible=fail, writable_groups=fail, save_group=fail)
    with caplog.at_level(logging.ERROR, logger="dash_cockpit"):
        items, where, disabled, status = actions.opened(store)
        assert (
            items == [] and disabled and "could not" in status and "could not" in where
        )
        assert not actions.deletable(store, actions.value("", "A"))
        assert "could not" in actions.save(store, STATE, BACKENDS, "A")[1]
        assert "could not" in actions.load(store, actions.value("", "A"))[1]
    assert "no session" in caplog.text


def test_load_preset_gives_the_landing():
    store = MemoryStore()
    store._presets[("", "X")] = write_preset(
        STATE, BACKENDS, group="", name="X", page="two", focus="walk-2"
    )
    preset, message, notes = actions.load_preset(store, actions.value("", "X"))
    assert message == "Loaded: X" and notes == []
    assert (preset["page"], preset["focus"]) == ("two", "walk-2")
    assert actions.landing(preset) == {"page": "/two", "focus": "walk-2"}
    assert actions.landing({"state": {}}) is None
