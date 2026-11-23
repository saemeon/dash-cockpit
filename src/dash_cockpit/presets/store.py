"""Preset stores: named, pinned states by group and name, in memory or in files.

A preset is the frozen saved format (``core.saved.write_preset``): ``{"v", "kind",
"group", "name", "state"}``. A store keeps such objects and reads nothing else; the
caller reads a preset with the limits of saved states (``core.saved.read_preset``).
A group is an opaque namespace (``""``, ``"global"``, ``"team:x"``, ``"user:alice"``).
Standard library and ``core`` only.
"""

import hashlib
import json
import logging
import os
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable

from dash_cockpit.core.saved import MAX_JSON, MAX_TITLE, read_preset

logger = logging.getLogger(__name__)

#: The longest safe stem of a file or folder name (the hash suffix follows it).
MAX_STEM = 64
#: The characters a safe stem keeps; every other character becomes ``_``.
UNSAFE = re.compile(r"[^A-Za-z0-9_-]")

Key = tuple[str, str]


@runtime_checkable
class Store(Protocol):
    """The interface of a preset store; a missing preset raises ``KeyError``, a forbidden write ``PermissionError``."""

    def keys(self) -> list[Key]:
        """Return the ``(group, name)`` of every preset the viewer sees, in display order."""
        ...

    def get(self, group: str, name: str) -> dict:
        """Return a preset as stored (not yet read with limits)."""
        ...

    def put(self, preset: dict) -> None:
        """Insert a preset or replace the one of the same group and name."""
        ...

    def remove(self, group: str, name: str) -> None:
        """Delete a preset."""
        ...

    def save_group(self) -> str | None:
        """Return the group new presets go into; None if the viewer may not save."""
        ...

    def writable(self, group: str, name: str) -> bool:
        """Return whether the viewer may replace or delete this preset."""
        ...


def check(preset: object) -> dict:
    """Return a preset that a store may keep; raise ``ValueError`` if it cannot be read or has no name."""
    found, notes = read_preset(preset)
    if found is None:
        raise ValueError(f"not a preset: {'; '.join(notes)}")
    assert isinstance(preset, dict)  # read_preset reads dicts only
    name, group = preset.get("name"), preset.get("group")
    if not isinstance(name, str) or not name.strip() or len(name) > MAX_TITLE:
        raise ValueError(f"a preset's name has 1 to {MAX_TITLE} characters")
    if not isinstance(group, str) or len(group) > MAX_TITLE:
        raise ValueError(f"a preset's group is text of at most {MAX_TITLE} characters")
    return preset


def safe_name(value: str) -> str:
    """Return a file-system-safe name for a group or preset name: a safe stem, ``-``, and the first 8 hex characters of the SHA-256 of ``value``.

    The stem keeps letters, digits, ``-`` and ``_`` (others become ``_``), at most
    ``MAX_STEM`` of them; the hash keeps ``a/b`` and ``a_b`` apart.
    """
    stem = UNSAFE.sub("_", value)[:MAX_STEM] or "_"
    return f"{stem}-{hashlib.sha256(value.encode()).hexdigest()[:8]}"


class MemoryStore:
    """A store in a dict, for tests and demos: every preset visible and writable.

    Parameters
    ----------
    initial
        Presets to start with.
    """

    def __init__(self, initial: Sequence[dict] = ()) -> None:
        self._presets: dict[Key, dict] = {}
        for preset in initial:
            self.put(preset)

    def keys(self) -> list[Key]:
        """Return the ``(group, name)`` of every preset, in the order of insertion."""
        return list(self._presets)

    def get(self, group: str, name: str) -> dict:
        """Return a preset; raise ``KeyError`` if there is none."""
        if (group, name) not in self._presets:
            raise KeyError(f"no preset {group!r}/{name!r}")
        return self._presets[(group, name)]

    def put(self, preset: dict) -> None:
        """Insert or replace a preset; raise ``ValueError`` if it cannot be read."""
        check(preset)
        self._presets[(preset["group"], preset["name"])] = preset

    def remove(self, group: str, name: str) -> None:
        """Delete a preset; raise ``KeyError`` if there is none."""
        if (group, name) not in self._presets:
            raise KeyError(f"no preset {group!r}/{name!r}")
        del self._presets[(group, name)]

    def save_group(self) -> str:
        """Return ``""``: new presets are ungrouped."""
        return ""

    def writable(self, group: str, name: str) -> bool:
        """Return True."""
        return True


class FileStore:
    """A store in a folder: ``<root>/<group>/<name>.json``, each name made safe (``safe_name``); an ungrouped preset (``""``) lies in the root.

    Writes are atomic (a temporary file, then a rename). A path that resolves outside
    the root (a linked folder, say) is refused: a write raises ``PermissionError``, a
    read finds nothing. A file that cannot be read is skipped with a log entry.

    Parameters
    ----------
    root
        The folder of the preset files, made on the first save.
    seed
        Presets shipped with the app: shown first (when their group is visible), never
        written, replaced or deleted.
    visible
        The groups the viewer sees, asked on each call (so it can read the request).
        None: ``["global", "user:<u>"]`` with a user ``u`` (``user_env``), else
        ``["global", ""]``.
    writable_groups
        The groups the viewer may save to and delete from, asked on each call. None:
        ``["user:<u>"]`` with a user, else ``[""]`` (one local user, no groups).
    save_group
        The group new presets go into. None: ``"user:<u>"`` with a user, else ``""``.
    user_env
        The environment variable that names the user, read by the defaults.
    """

    def __init__(
        self,
        root: str | os.PathLike,
        *,
        seed: Sequence[dict] = (),
        visible: Callable[[], list[str]] | None = None,
        writable_groups: Callable[[], list[str]] | None = None,
        save_group: Callable[[], str | None] | None = None,
        user_env: str = "COCKPIT_USER",
    ) -> None:
        self.root = Path(root)
        self._seed = {(p["group"], p["name"]): p for p in map(check, seed)}
        self._user_env = user_env
        self._visible = visible or self._default_visible
        self._writable = writable_groups or self._default_writable
        self._save_group = save_group or self._default_save_group

    def _user(self) -> str | None:
        return os.environ.get(self._user_env) or None

    def _default_visible(self) -> list[str]:
        user = self._user()
        return ["global", f"user:{user}"] if user else ["global", ""]

    def _default_writable(self) -> list[str]:
        user = self._user()
        return [f"user:{user}"] if user else [""]

    def _default_save_group(self) -> str:
        user = self._user()
        return f"user:{user}" if user else ""

    def folder(self, group: str) -> Path:
        """Return the folder of a group's presets."""
        return self.root / safe_name(group) if group else self.root

    def path(self, group: str, name: str) -> Path:
        """Return the file of a preset."""
        return self.folder(group) / f"{safe_name(name)}.json"

    def _inside(self, path: Path) -> bool:
        return path.resolve().is_relative_to(self.root.resolve())

    def _read(self, path: Path, group: str) -> dict | None:
        """Return the preset in a file, its group the folder's; None if it cannot be read."""
        try:
            if not self._inside(path) or path.stat().st_size > MAX_JSON:
                raise ValueError("outside the root or too large")
            preset = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(preset, dict):
                preset["group"] = group
            return check(preset)
        except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
            logger.warning("preset file skipped: %s (%s)", path, error)
            return None

    def keys(self) -> list[Key]:
        """Return the visible presets: the seed's first, then each visible group's files by name."""
        visible = self._visible()
        found = [key for key in self._seed if key[0] in visible]
        for group in dict.fromkeys(visible):
            folder = self.folder(group)
            if not folder.is_dir():
                continue
            names = []
            for path in folder.glob("*.json"):
                preset = self._read(path, group)
                if preset is not None and (group, preset["name"]) not in self._seed:
                    names.append(preset["name"])
            found += [(group, name) for name in sorted(names)]
        return found

    def get(self, group: str, name: str) -> dict:
        """Return a visible preset; raise ``KeyError`` if there is none, it is not visible, or it cannot be read."""
        if group not in self._visible():
            raise KeyError(f"no preset {group!r}/{name!r}")
        if (group, name) in self._seed:
            return self._seed[(group, name)]
        path = self.path(group, name)
        preset = self._read(path, group) if path.is_file() else None
        if preset is None or preset["name"] != name:
            raise KeyError(f"no preset {group!r}/{name!r}")
        return preset

    def _check_writable(self, group: str, name: str) -> Path:
        if (group, name) in self._seed:
            raise PermissionError(f"preset {group!r}/{name!r} is seeded and read-only")
        writable = self._writable()
        if group not in writable:
            raise PermissionError(
                f"group {group!r} is not writable (writable: {writable})"
            )
        path = self.path(group, name)
        if not self._inside(path):
            raise PermissionError(
                f"preset {group!r}/{name!r} lies outside the store's root"
            )
        return path

    def put(self, preset: dict) -> None:
        """Write a preset; raise ``ValueError`` if it cannot be read, ``PermissionError`` if its group is not writable or it is seeded."""
        check(preset)
        target = self._check_writable(preset["group"], preset["name"])
        target.parent.mkdir(parents=True, exist_ok=True)
        if not self._inside(target):
            raise PermissionError(
                f"preset {preset['group']!r}/{preset['name']!r} lies outside the store's root"
            )
        temporary = target.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(preset, indent=1, sort_keys=True), encoding="utf-8"
        )
        temporary.replace(target)

    def remove(self, group: str, name: str) -> None:
        """Delete a preset; raise ``PermissionError`` if its group is not writable or it is seeded, ``KeyError`` if there is none."""
        target = self._check_writable(group, name)
        if not target.is_file():
            raise KeyError(f"no preset {group!r}/{name!r}")
        target.unlink()

    def save_group(self) -> str | None:
        """Return the group new presets go into; None if it is not writable."""
        group = self._save_group()
        return group if group is not None and group in self._writable() else None

    def writable(self, group: str, name: str) -> bool:
        """Return whether the viewer may replace or delete this preset."""
        return (group, name) not in self._seed and group in self._writable()
