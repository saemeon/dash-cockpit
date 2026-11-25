"""The palette's commands: plain mappings, made per opening from the state and the page, and checked.

A command has the keys ``value`` (unique), ``label`` and ``group`` (the heading it is
listed under), and exactly one action:

- ``click``: the id of a component (a string or a dict id) the browser clicks;
- ``set``: ``[id, property, value]``, a property the browser sets;
- ``run``: a function ``run(state) -> (state or None, note)`` the server calls; the
  state replaces the state store (None: it stays), the note goes into the header. A
  third item, ``{"page": path or None, "focus": tile id or None}``, makes the app go
  to that page and scroll to that tile (the shell's ``ck-landing``).

A plug-in of ``build`` adds commands with a method ``commands(state)`` that returns a
list of such mappings; the palette asks every plug-in that has one.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING

from dash_cockpit.core.state import State
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell.panels import has_settings

if TYPE_CHECKING:
    from dash_cockpit.shell.context import Cockpit

logger = logging.getLogger(__name__)

#: The keys of a command's action; a command has exactly one.
ACTIONS = ("click", "set", "run")
#: The shell's actions: value, label, action key, action.
SHELL = (
    ("copy-link", "Copy link", "click", "ck-copy"),
    ("toggle-sidebar", "Toggle sidebar", "click", "ck-toggle-left"),
    ("toggle-settings", "Toggle settings", "click", "ck-toggle-right"),
    ("scheme:light", "Colour scheme: light", "set", ["ck-scheme-choice", "value", "light"]),
    ("scheme:dark", "Colour scheme: dark", "set", ["ck-scheme-choice", "value", "dark"]),
    ("scheme:auto", "Colour scheme: system", "set", ["ck-scheme-choice", "value", "auto"]),
)  # fmt: skip


def _problem(command: object) -> str | None:
    """Return why a command cannot be used, else None."""
    if not isinstance(command, Mapping):
        return "not a mapping"
    for key in ("value", "label", "group"):
        if not isinstance(command.get(key), str) or not command[key]:
            return f"no {key}"
    acts = [a for a in ACTIONS if a in command]
    if len(acts) != 1:
        return f"not exactly one of {', '.join(ACTIONS)}"
    act = command[acts[0]]
    if acts[0] == "click" and not isinstance(act, str | Mapping):
        return "click is not an id"
    if acts[0] == "set" and not (
        isinstance(act, Sequence) and not isinstance(act, str) and len(act) == 3
    ):
        return "set is not [id, property, value]"
    if acts[0] == "run" and not callable(act):
        return "run is not a function"
    return None


def checked(cockpit: "Cockpit", found: Sequence[object]) -> list[dict]:
    """Return the commands that can be used, the first of each value; log the others."""
    kept: dict[str, dict] = {}
    for command in found:
        problem = _problem(command)
        if problem is None and isinstance(command, Mapping):
            if command["value"] in kept:
                problem = "a value given twice"
            else:
                kept[command["value"]] = dict(command)
        if problem is not None:
            logger.warning("palette: skipped %r: %s", command, problem)
    return list(kept.values())


def _of_plugins(cockpit: "Cockpit", state: State | None) -> list:
    """Return the plug-ins' commands; a plug-in that fails is logged and left out."""
    found: list = []
    for plugin in cockpit.options.plugins:
        source: Callable | None = getattr(plugin, "commands", None)
        if not callable(source):
            continue
        try:
            found += list(source(state))
        except Exception:
            logger.exception("palette: the commands of %r failed", plugin)
    return found


def commands(
    cockpit: "Cockpit", state: State | None, pathname: str | None
) -> list[dict]:
    """Return the palette's commands: go to each page, the settings of each tile on the page shown that has any, the shell's actions, then the plug-ins' commands, checked.

    Parameters
    ----------
    cockpit
        The app's context.
    state
        The state in force; None: the start state.
    pathname
        The path shown; it names the page.
    """
    held = state if state is not None else cockpit.start
    found: list = [
        {
            "value": f"page:{p.id}",
            "label": p.label,
            "group": "Pages",
            "set": ["ck-url", "pathname", "/" + p.id],
        }
        for p in cockpit.pages(held)
    ]
    nodes = {n["id"]: n for n in held["nodes"]}
    page = cockpit.page(held, pathname)
    found += [
        {
            "value": f"settings:{i}",
            "label": f"Settings: {cockpit.title(nodes[i])}",
            "group": "Tiles",
            "click": cid(i, "menu", "settings"),
        }
        for i in cockpit.page_tiles(held, page)
        # a tile whose settings would be empty (``panels.has_settings``) is left out
        if i in nodes and has_settings(held, i, cockpit.backends)
    ]
    found += [
        {"value": value, "label": label, "group": "Actions", key: act}
        for value, label, key, act in SHELL
    ]
    found += _of_plugins(cockpit, state)
    return checked(cockpit, found)


def entries(found: Sequence[Mapping]) -> list[dict]:
    """Return the commands as the browser holds them: a function to run becomes ``"run": True``."""
    return [{**c, "run": True} if "run" in c else dict(c) for c in found]


def data(found: Sequence[Mapping]) -> list[dict]:
    """Return the dialog's list: the commands' values and labels under their groups, in the order the groups first come."""
    groups: dict[str, list] = {}
    for c in found:
        groups.setdefault(c["group"], []).append(
            {"value": c["value"], "label": c["label"]}
        )
    return [{"group": g, "items": items} for g, items in groups.items()]


def run(
    cockpit: "Cockpit", state: State | None, pathname: str | None, value: object
) -> tuple[State | None, str, dict | None]:
    """Run the chosen command's function on the state; return the new state (None: unchanged), a note and where to land (None: nowhere).

    The commands are made again, as at opening; a command gone since, or one that
    fails, gives a note and no state.
    """
    command = next(
        (
            c
            for c in commands(cockpit, state, pathname)
            if c["value"] == value and "run" in c
        ),
        None,
    )
    if command is None:
        return None, f"No command {value}.", None
    try:
        found = command["run"](state)
        new, note = found[0], found[1]
        lands = found[2] if len(found) > 2 and isinstance(found[2], dict) else None
    except Exception as error:
        logger.exception("palette: %s failed", value)
        return (
            None,
            f"{command['label']} failed: {type(error).__name__}: {error}",
            None,
        )
    return new, str(note or ""), lands
