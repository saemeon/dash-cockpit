"""The presets dialog: a header button, a dialog to save, load and delete named states, and its callbacks.

``build(presets=plugin(store))`` puts the button in the header, the dialog in the
layout, and registers the callbacks. The callbacks only pass their inputs to
``presets.actions``. A loaded preset replaces the state store ``ck-state`` and raises
``ck-rev``, so the drawn controls follow; the header's notes name what the limits of
saved states changed.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

import dash_mantine_components as dmc
from dash import Dash, Input, Output, State, no_update

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.kit.patch import changes
from dash_cockpit.presets import actions
from dash_cockpit.presets.store import Store
from dash_cockpit.shell.plugins import header_button

if TYPE_CHECKING:
    from dash_cockpit.shell.context import Cockpit

BUTTON = "ck-presets"
MODAL = "ck-presets-modal"
LIST = "ck-presets-list"
LOAD = "ck-presets-load"
DELETE = "ck-presets-delete"
NAME = "ck-presets-name"
SAVE = "ck-presets-save"
DESTINATION = "ck-presets-destination"
STATUS = "ck-presets-status"


def button() -> dmc.Button:
    """Return the header's "Presets" button."""
    return header_button("Presets", "presets", id=BUTTON)


def dialog() -> dmc.Modal:
    """Return the presets dialog: the list with "Load" and "Delete", then a name with "Save", then a status line."""
    body = [
        dmc.Select(id=LIST, label="Saved presets", data=[], value=None, placeholder="No preset chosen", searchable=True, clearable=True, comboboxProps={"withinPortal": False}),
        dmc.Group(
            [
                dmc.Button("Load", id=LOAD, n_clicks=0, size="xs", disabled=True),
                dmc.Button("Delete", id=DELETE, n_clicks=0, size="xs", color="red", variant="light", disabled=True),
            ],
            gap="xs", mt="xs",
        ),
        dmc.Divider(my="md"),
        dmc.Group(
            [
                dmc.TextInput(id=NAME, label="Save the current state as", placeholder="Name", value="", style={"flex": 1}),
                dmc.Button("Save", id=SAVE, n_clicks=0, size="sm"),
            ],
            align="flex-end", gap="xs", wrap="nowrap",
        ),
        dmc.Text(id=DESTINATION, c="dimmed", size="xs", mt=4),
        dmc.Text("A preset of the same name is replaced.", c="dimmed", size="xs"),
        dmc.Text(id=STATUS, size="sm", mt="md"),
    ]  # fmt: skip
    return dmc.Modal(
        body, id=MODAL, title="Presets", opened=False, centered=True, size="md"
    )


def register(app: Dash, store: Store, backends: Mapping[str, Backend]) -> None:
    """Register the dialog's callbacks.

    Parameters
    ----------
    app
        The Dash app, its layout with ``button`` and ``dialog``.
    store
        Where the presets are kept.
    backends
        The backends, by id: a saved state is pinned against them.
    """

    @app.callback(
        Output(MODAL, "opened"),
        Output(LIST, "data"),
        Output(LIST, "value"),
        Output(DESTINATION, "children"),
        Output(SAVE, "disabled"),
        Output(STATUS, "children"),
        Input(BUTTON, "n_clicks"),
        prevent_initial_call=True,
    )
    def open_presets(n: int | None) -> tuple:
        if not n:
            return (no_update,) * 6
        found, where, disabled, status = actions.opened(store)
        return True, found, None, where, disabled, status

    @app.callback(
        Output(LOAD, "disabled"),
        Output(DELETE, "disabled"),
        Input(LIST, "value"),
    )
    def choose(chosen: str | None) -> tuple:
        return actions.key_of(chosen) is None, not actions.deletable(store, chosen)

    @app.callback(
        Output(LIST, "data", allow_duplicate=True),
        Output(LIST, "value", allow_duplicate=True),
        Output(NAME, "value"),
        Output(STATUS, "children", allow_duplicate=True),
        Input(SAVE, "n_clicks"),
        State(NAME, "value"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def save(n: int | None, name: str | None, state: CockpitState | None) -> tuple:
        if not n:
            return (no_update,) * 4
        saved, message = actions.save(store, state, backends, name)
        if saved is None:
            return no_update, no_update, no_update, message
        return actions.options(store), saved, "", message

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-rev", "data", allow_duplicate=True),
        Output(MODAL, "opened", allow_duplicate=True),
        Output(STATUS, "children", allow_duplicate=True),
        Output("ck-notes", "children", allow_duplicate=True),
        Output("ck-landing", "data", allow_duplicate=True),
        Input(LOAD, "n_clicks"),
        State(LIST, "value"),
        State("ck-rev", "data"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def load(
        n: int | None, chosen: str | None, rev: int | None, held: CockpitState | None
    ) -> tuple:
        if not n:
            return (no_update,) * 6
        preset, message, notes = actions.load_preset(store, chosen)
        if preset is None:
            return no_update, no_update, no_update, message, no_update, no_update
        state, lands = preset["state"], actions.landing(preset)
        # the header names only what the limits changed (and drops an older note); a
        # patch of what differs when the nodes are the same, else the whole state
        return (
            changes(held, state) if held is not None else state,
            (rev or 0) + 1,
            False,
            message,
            ("Preset: " + "; ".join(notes)) if notes else "",
            {**lands, "n": (rev or 0) + 1} if lands else no_update,
        )

    @app.callback(
        Output(LIST, "data", allow_duplicate=True),
        Output(LIST, "value", allow_duplicate=True),
        Output(STATUS, "children", allow_duplicate=True),
        Input(DELETE, "n_clicks"),
        State(LIST, "value"),
        prevent_initial_call=True,
    )
    def delete(n: int | None, chosen: str | None) -> tuple:
        if not n:
            return (no_update,) * 3
        deleted, message = actions.delete(store, chosen)
        if not deleted:
            return no_update, no_update, message
        return actions.options(store), None, message


@dataclass(frozen=True)
class Plugin:
    """The presets dialog over a store, for ``build(presets=...)`` (the shell's ``Plugin``): ``header`` and ``dialogs`` go into the layout, ``register`` wires them."""

    store: Store

    def head(self) -> str:
        """Return the HTML for the index page's head: none."""
        return ""

    def header(self) -> list:
        """Return the header's components."""
        return [button()]

    def dialogs(self) -> list:
        """Return the dialogs at the layout's root."""
        return [dialog()]

    def register(self, app: Dash, cockpit: "Cockpit") -> None:
        """Register the callbacks, a saved state pinned against the cockpit's backends."""
        register(app, self.store, cockpit.backends)

    def commands(self, state: CockpitState | None) -> list[dict]:
        """Return the command palette's commands (``palette.commands``): open the dialog, and load each preset."""
        opener: dict = {
            "value": "presets:open",
            "label": "Presets…",
            "group": "Presets",
            "click": BUTTON,
        }
        loads: list[dict] = [
            {
                "value": f"presets:load:{o['value']}",
                "label": f"Load preset: {o['label']}",
                "group": "Presets",
                "run": partial(_load, self.store, o["value"]),
            }
            for o in actions.options(self.store)
        ]
        return [opener, *loads]


def _load(store: Store, chosen: str, state: CockpitState | None) -> tuple:
    """Return a preset's state (None if it cannot be loaded), the header's note and where it lands (``actions.landing``), for the command palette."""
    preset, message, notes = actions.load_preset(store, chosen)
    note = message + (f" ({'; '.join(notes)})" if notes else "")
    return (preset["state"] if preset else None), note, actions.landing(preset)


def plugin(store: Store) -> Plugin:
    """Return the presets dialog over a store, for ``build(presets=...)``."""
    if not isinstance(store, Store):
        raise TypeError(f"not a preset store: {store!r}")
    return Plugin(store)
