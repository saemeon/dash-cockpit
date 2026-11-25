"""What the presets dialog does, without Dash: list, save, load and delete, each returning what the dialog shows.

The dialog's callbacks (``presets.ui``) only pass their inputs here. Nothing here
raises, on a viewer's input or on a store that fails: a refusal is a message, and a
store's error is logged and named in a message.
"""

import json
import logging
from collections.abc import Mapping

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.saved import MAX_TITLE, read_preset, write_preset
from dash_cockpit.core.state import State
from dash_cockpit.presets.store import Key, Store

logger = logging.getLogger("dash_cockpit")


def _message(what: str) -> str:
    return f"The presets could not be {what} (see the log)."


def _failed(what: str) -> str:
    """Log the error being handled and return the viewer's message; the error's text stays in the log."""
    logger.exception("preset store failed: the presets could not be %s", what)
    return _message(what)


def label(group: str, name: str) -> str:
    """Return a preset's label in the list: ``"<group> / <name>"``, or the name alone when ungrouped."""
    return f"{group} / {name}" if group else name


def value(group: str, name: str) -> str:
    """Return a preset's value in the list: its group and name as JSON."""
    return json.dumps({"group": group, "name": name}, sort_keys=True)


def key_of(chosen: object) -> Key | None:
    """Return the ``(group, name)`` of a list value; None if it is not one."""
    if not isinstance(chosen, str):
        return None
    try:
        found = json.loads(chosen)
    except ValueError:
        return None
    if (
        not isinstance(found, dict)
        or not isinstance(found.get("group"), str)
        or not isinstance(found.get("name"), str)
    ):
        return None
    return found["group"], found["name"]


def _listing(store: Store) -> tuple[list[dict], str]:
    try:
        keys = store.keys()
        found = [{"value": value(g, n), "label": label(g, n)} for g, n in keys]
    except Exception:
        return [], _failed("listed")
    return found, ""


def options(store: Store) -> list[dict]:
    """Return the dialog's list: a ``{"value", "label"}`` per visible preset; empty if the store fails."""
    return _listing(store)[0]


def _save_group(store: Store) -> tuple[str | None, str]:
    try:
        return store.save_group(), ""
    except Exception:
        return None, _failed("reached")


def _where(group: str | None) -> str:
    if group is None:
        return "You may not save presets here."
    return f"Saves to: {group}" if group else "Saves ungrouped."


def destination(store: Store) -> str:
    """Return the line that says where a new preset goes."""
    group, problem = _save_group(store)
    return problem or _where(group)


def opened(store: Store) -> tuple[list[dict], str, bool, str]:
    """Return what the opened dialog shows: the list, the destination line, whether saving is off, and a status (a store's error, or empty)."""
    found, listed = _listing(store)
    group, reached = _save_group(store)
    status = listed or reached
    return found, reached or _where(group), group is None, status


def deletable(store: Store, chosen: object) -> bool:
    """Return whether the chosen preset may be deleted; False if the store fails."""
    key = key_of(chosen)
    if key is None:
        return False
    try:
        return bool(store.writable(*key))
    except Exception:
        _failed("checked")
        return False


def save(
    store: Store, state: State | None, backends: Mapping[str, Backend], name: object
) -> tuple[str | None, str]:
    """Save the state, pinned, under a name in the store's save group; return the new preset's list value (None if not saved) and a message.

    A preset of the same group and name is replaced.
    """
    name = name.strip() if isinstance(name, str) else ""
    if not name:
        return None, "Enter a name."
    if len(name) > MAX_TITLE:
        return None, f"A name has at most {MAX_TITLE} characters."
    group, problem = _save_group(store)
    if problem:
        return None, _message("saved")
    if group is None:
        return None, "You may not save presets here."
    if state is None:
        return None, "Nothing to save yet."
    try:
        store.put(write_preset(state, backends, group=group, name=name))
    except (OSError, ValueError, PermissionError) as error:
        return None, f"Not saved: {error}"
    except Exception:
        return None, _failed("saved")
    return value(group, name), f"Saved: {label(group, name)}"


def load_preset(store: Store, chosen: object) -> tuple[dict | None, str, list[str]]:
    """Return the chosen preset as ``core.saved.read_preset`` reads it (None if it cannot be loaded), a message, and the notes of the limits."""
    key = key_of(chosen)
    if key is None:
        return None, "Choose a preset.", []
    try:
        stored = store.get(*key)
    except (KeyError, OSError):
        return None, f"No preset {label(*key)}.", []
    except Exception:
        return None, _failed("loaded"), []
    preset, notes = read_preset(stored)
    if preset is None:
        return (
            None,
            f"Preset {label(*key)} could not be read: {'; '.join(notes)}",
            notes,
        )
    return preset, f"Loaded: {label(*key)}", notes


def load(store: Store, chosen: object) -> tuple[State | None, str, list[str]]:
    """Return the chosen preset's state, read with the limits of saved states (None if it cannot be loaded), a message, and the notes of the limits."""
    preset, message, notes = load_preset(store, chosen)
    return (preset["state"] if preset else None), message, notes


def landing(preset: dict | None) -> dict | None:
    """Return where a loaded preset lands: ``{"page": path or None, "focus": tile id or None}``; None when it names neither."""
    if not preset or ("page" not in preset and "focus" not in preset):
        return None
    page = preset.get("page")
    return {
        "page": f"/{page}" if page is not None else None,
        "focus": preset.get("focus"),
    }


def delete(store: Store, chosen: object) -> tuple[bool, str]:
    """Delete the chosen preset; return whether it was deleted and a message."""
    key = key_of(chosen)
    if key is None:
        return False, "Choose a preset."
    try:
        store.remove(*key)
    except KeyError:
        return False, f"No preset {label(*key)}."
    except (OSError, PermissionError) as error:
        return False, f"Not deleted: {error}"
    except Exception:
        return False, _failed("deleted")
    return True, f"Deleted: {label(*key)}"
