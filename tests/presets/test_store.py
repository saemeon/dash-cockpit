"""Preset stores, ported from the legacy ``_presets`` tests: memory and file stores, groups and permissions, safe names with a hash suffix and the root check (BP §7.3)."""

import json
import logging
import shutil
from pathlib import Path

import pytest

from dash_cockpit.core.saved import MAX_JSON, read_preset, write_preset
from dash_cockpit.presets.store import FileStore, MemoryStore, Store, check, safe_name

GOLDEN = Path(__file__).resolve().parents[1] / "core" / "golden" / "preset_v1.json"


def preset(name: str, group: str = "", seed: int = 1) -> dict:
    """Return a preset in the frozen format (no backends: the values are kept as given)."""
    state = {
        "v": 1,
        "nodes": [
            {
                "id": "walk-1",
                "backend": "walk",
                "group": "series",
                "values": {"seed": seed},
            }
        ],
    }
    return write_preset(state, {}, group=group, name=name)


def seed_of(found: dict) -> int:
    return found["state"]["nodes"][0]["values"]["seed"]


# ---------------------------------------------------------------- check


def test_check_takes_a_written_preset():
    p = preset("X", "g")
    assert check(p) is p


@pytest.mark.parametrize(
    "bad",
    [
        {
            "v": 1,
            "kind": "recipe",
            "name": "X",
            "group": "",
            "state": {"v": 1, "nodes": []},
        },
        {
            "v": 2,
            "kind": "preset",
            "name": "X",
            "group": "",
            "state": {"v": 1, "nodes": []},
        },
        {"v": 1, "kind": "preset", "name": "X", "group": "", "state": "nope"},
        {
            "v": 1,
            "kind": "preset",
            "name": "  ",
            "group": "",
            "state": {"v": 1, "nodes": []},
        },
        {
            "v": 1,
            "kind": "preset",
            "name": "x" * 201,
            "group": "",
            "state": {"v": 1, "nodes": []},
        },
        {
            "v": 1,
            "kind": "preset",
            "name": "X",
            "group": 3,
            "state": {"v": 1, "nodes": []},
        },
        ["not", "a", "dict"],
    ],
)
def test_check_refuses_what_is_no_preset(bad):
    with pytest.raises(ValueError):
        check(bad)


# ---------------------------------------------------------------- safe names


def test_safe_name_is_a_stem_and_a_hash():
    # sha256("a/b") starts c14cddc0, sha256("a_b") 648fa9b3
    assert safe_name("a/b") == "a_b-c14cddc0"
    assert safe_name("a_b") == "a_b-648fa9b3"
    assert safe_name("") == "_-e3b0c442"  # sha256 of the empty string


def test_safe_name_caps_the_stem():
    found = safe_name("x" * 500)
    assert len(found) == 64 + 1 + 8


def test_a_slash_and_an_underscore_no_longer_collide(tmp_path):
    store = FileStore(tmp_path)
    store.put(preset("a/b", seed=1))
    store.put(preset("a_b", seed=2))
    assert store.keys() == [("", "a/b"), ("", "a_b")]
    assert seed_of(store.get("", "a/b")) == 1
    assert seed_of(store.get("", "a_b")) == 2
    assert len(list(tmp_path.glob("*.json"))) == 2


def test_groups_with_a_slash_and_an_underscore_no_longer_collide(tmp_path):
    store = FileStore(
        tmp_path, visible=lambda: ["a/b", "a_b"], writable_groups=lambda: ["a/b", "a_b"]
    )
    store.put(preset("X", "a/b", seed=1))
    store.put(preset("X", "a_b", seed=2))
    assert seed_of(store.get("a/b", "X")) == 1
    assert seed_of(store.get("a_b", "X")) == 2


# ---------------------------------------------------------------- memory store


class TestMemoryStore:
    def test_satisfies_protocol(self):
        assert isinstance(MemoryStore(), Store)

    def test_initial_presets(self):
        store = MemoryStore([preset("A", "g1"), preset("B", "g2")])
        assert store.keys() == [("g1", "A"), ("g2", "B")]

    def test_put_then_get(self):
        store = MemoryStore()
        store.put(preset("X", "g", seed=7))
        assert seed_of(store.get("g", "X")) == 7

    def test_put_replaces(self):
        store = MemoryStore()
        store.put(preset("X", seed=1))
        store.put(preset("X", seed=2))
        assert seed_of(store.get("", "X")) == 2
        assert store.keys() == [("", "X")]

    def test_same_name_in_two_groups(self):
        store = MemoryStore()
        store.put(preset("Standard", "finance"))
        store.put(preset("Standard", "ops"))
        assert len(store.keys()) == 2

    def test_get_missing_raises(self):
        with pytest.raises(KeyError):
            MemoryStore().get("g", "ghost")

    def test_remove(self):
        store = MemoryStore([preset("X", "g")])
        store.remove("g", "X")
        assert store.keys() == []
        with pytest.raises(KeyError):
            store.remove("g", "X")

    def test_put_refuses_what_is_no_preset(self):
        with pytest.raises(ValueError):
            MemoryStore().put({"name": "X"})

    def test_everything_writable(self):
        assert MemoryStore().save_group() == ""
        assert MemoryStore().writable("any", "thing")


# ---------------------------------------------------------------- file store: defaults


class TestFileStoreDefaults:
    """The default groups read the user from ``COCKPIT_USER``."""

    def test_without_a_user_only_the_ungrouped_is_writable(self, tmp_path, monkeypatch):
        monkeypatch.delenv("COCKPIT_USER", raising=False)
        store = FileStore(tmp_path)
        with pytest.raises(PermissionError):
            store.put(preset("X", "user:anyone"))
        store.put(preset("X"))
        assert store.keys() == [("", "X")]
        assert store.save_group() == ""

    def test_a_user_writes_their_group(self, tmp_path, monkeypatch):
        monkeypatch.setenv("COCKPIT_USER", "alice")
        store = FileStore(tmp_path)
        store.put(preset("X", "user:alice", seed=3))
        assert seed_of(store.get("user:alice", "X")) == 3
        assert store.save_group() == "user:alice"
        with pytest.raises(PermissionError):
            store.put(preset("Y"))

    def test_other_variable_name(self, tmp_path, monkeypatch):
        monkeypatch.setenv("MY_USER_VAR", "bob")
        monkeypatch.delenv("COCKPIT_USER", raising=False)
        assert FileStore(tmp_path, user_env="MY_USER_VAR").save_group() == "user:bob"

    def test_a_save_group_that_is_not_writable_means_no_saving(self, tmp_path):
        store = FileStore(
            tmp_path, writable_groups=lambda: ["a"], save_group=lambda: "b"
        )
        assert store.save_group() is None


# ---------------------------------------------------------------- file store: groups


class TestFileStoreGroups:
    def test_visible_groups_filter_the_seed(self, tmp_path):
        store = FileStore(
            tmp_path,
            visible=lambda: ["global", "team:finance", "user:alice"],
            writable_groups=lambda: ["user:alice", "team:finance"],
            seed=[
                preset("A", "global"),
                preset("B", "team:finance"),
                preset("C", "team:other"),
            ],
        )
        assert set(store.keys()) == {("global", "A"), ("team:finance", "B")}

    def test_a_team_preset_goes_into_the_team_folder(self, tmp_path):
        store = FileStore(
            tmp_path,
            visible=lambda: ["team:finance"],
            writable_groups=lambda: ["team:finance"],
        )
        store.put(preset("Q1", "team:finance"))
        assert (tmp_path / "team_finance-7123cc3e" / "Q1-32d833f3.json").is_file()
        assert not list(tmp_path.rglob("*.tmp"))

    def test_put_to_a_group_not_writable_raises(self, tmp_path):
        store = FileStore(tmp_path, writable_groups=lambda: ["user:alice"])
        with pytest.raises(PermissionError, match="not writable"):
            store.put(preset("X", "team:finance"))

    def test_remove_in_a_group_not_writable_raises(self, tmp_path):
        writer = FileStore(
            tmp_path,
            visible=lambda: ["team:finance"],
            writable_groups=lambda: ["team:finance"],
        )
        writer.put(preset("X", "team:finance"))
        store = FileStore(
            tmp_path,
            visible=lambda: ["team:finance"],
            writable_groups=lambda: ["user:alice"],
        )
        with pytest.raises(PermissionError, match="not writable"):
            store.remove("team:finance", "X")
        assert not store.writable("team:finance", "X")

    def test_seeded_presets_are_read_only(self, tmp_path):
        store = FileStore(
            tmp_path,
            seed=[preset("Standard", "global")],
            writable_groups=lambda: ["global"],
        )
        with pytest.raises(PermissionError, match="seeded"):
            store.put(preset("Standard", "global"))
        with pytest.raises(PermissionError, match="seeded"):
            store.remove("global", "Standard")
        assert not store.writable("global", "Standard")
        assert store.writable("global", "Other")

    def test_two_users_are_apart(self, tmp_path):
        current = {"user": "alice"}
        store = FileStore(
            tmp_path,
            visible=lambda: [f"user:{current['user']}"],
            writable_groups=lambda: [f"user:{current['user']}"],
        )
        store.put(preset("my_view", "user:alice"))
        current["user"] = "bob"
        store.put(preset("my_view", "user:bob"))
        assert store.keys() == [("user:bob", "my_view")]
        with pytest.raises(KeyError):
            store.get("user:alice", "my_view")

    def test_a_group_path_traversal_stays_inside(self, tmp_path):
        root = tmp_path / "root"
        store = FileStore(
            root,
            visible=lambda: ["../../../etc"],
            writable_groups=lambda: ["../../../etc"],
        )
        store.put(preset("../x", "../../../etc"))
        files = list(tmp_path.rglob("*.json"))
        assert len(files) == 1 and root in files[0].parents
        assert store.keys() == [("../../../etc", "../x")]

    def test_the_seed_shows_only_in_a_visible_group(self, tmp_path):
        store = FileStore(
            tmp_path,
            seed=[preset("A", "global"), preset("B", "team:hidden")],
            visible=lambda: ["global"],
        )
        assert store.keys() == [("global", "A")]
        with pytest.raises(KeyError):
            store.get("team:hidden", "B")

    def test_seed_first_then_files_by_name(self, tmp_path, monkeypatch):
        monkeypatch.delenv("COCKPIT_USER", raising=False)
        store = FileStore(tmp_path, seed=[preset("Shipped", "global")])
        for name in ("zeta", "Alpha", "beta"):
            store.put(preset(name))
        assert store.keys() == [
            ("global", "Shipped"),
            ("", "Alpha"),
            ("", "beta"),
            ("", "zeta"),
        ]


# ---------------------------------------------------------------- file store: root check and reading


class TestFileStoreRoot:
    def test_a_linked_group_folder_outside_the_root_is_refused(self, tmp_path):
        root, outside = tmp_path / "root", tmp_path / "outside"
        root.mkdir()
        outside.mkdir()
        (root / safe_name("team")).symlink_to(outside, target_is_directory=True)
        shutil.copy(GOLDEN, outside / f"{safe_name('Seed one and two')}.json")
        store = FileStore(
            root, visible=lambda: ["team"], writable_groups=lambda: ["team"]
        )
        with pytest.raises(PermissionError, match="outside"):
            store.put(preset("X", "team"))
        assert store.keys() == []
        with pytest.raises(KeyError):
            store.get("team", "Seed one and two")
        with pytest.raises(PermissionError, match="outside"):
            store.remove("team", "Seed one and two")
        assert list(outside.iterdir()) == [
            outside / f"{safe_name('Seed one and two')}.json"
        ]

    def test_the_golden_preset_reads_from_a_file(self, tmp_path):
        folder = tmp_path / safe_name("team")
        folder.mkdir()
        shutil.copy(GOLDEN, folder / f"{safe_name('Seed one and two')}.json")
        store = FileStore(tmp_path, visible=lambda: ["team"])
        assert store.keys() == [("team", "Seed one and two")]
        found, notes = read_preset(store.get("team", "Seed one and two"))
        assert notes == []
        assert found["state"] == json.loads(GOLDEN.read_text())["state"]

    def test_a_file_takes_its_folder_group(self, tmp_path):
        data = {**preset("X", "elsewhere")}
        (tmp_path / f"{safe_name('X')}.json").write_text(json.dumps(data))
        store = FileStore(tmp_path, visible=lambda: [""])
        assert store.keys() == [("", "X")]
        assert store.get("", "X")["group"] == ""

    def test_a_file_whose_name_differs_is_not_found(self, tmp_path):
        (tmp_path / f"{safe_name('X')}.json").write_text(json.dumps(preset("Y")))
        store = FileStore(tmp_path, visible=lambda: [""])
        with pytest.raises(KeyError):
            store.get("", "X")

    @pytest.mark.parametrize(
        "content", ["{not json", '{"v": 1, "kind": "preset"}', "[1, 2]", '"text"']
    )
    def test_a_file_that_cannot_be_read_is_skipped(self, tmp_path, caplog, content):
        (tmp_path / "broken.json").write_text(content)
        FileStore(tmp_path, visible=lambda: [""]).put(preset("ok"))
        with caplog.at_level(logging.WARNING, logger="dash_cockpit.presets.store"):
            assert FileStore(tmp_path, visible=lambda: [""]).keys() == [("", "ok")]
        assert "broken.json" in caplog.text

    def test_a_file_too_large_is_skipped(self, tmp_path):
        data = preset("big")
        data["pad"] = "x" * (MAX_JSON + 1)
        (tmp_path / f"{safe_name('big')}.json").write_text(json.dumps(data))
        store = FileStore(tmp_path, visible=lambda: [""])
        assert store.keys() == []
        with pytest.raises(KeyError):
            store.get("", "big")

    def test_remove_a_missing_preset_raises(self, tmp_path, monkeypatch):
        monkeypatch.delenv("COCKPIT_USER", raising=False)
        with pytest.raises(KeyError):
            FileStore(tmp_path).remove("", "ghost")

    def test_put_remove_round_trip(self, tmp_path, monkeypatch):
        monkeypatch.delenv("COCKPIT_USER", raising=False)
        store = FileStore(tmp_path)
        store.put(preset("X", seed=4))
        assert read_preset(json.loads(store.path("", "X").read_text()))[0] is not None
        store.remove("", "X")
        assert store.keys() == [] and not store.path("", "X").exists()
