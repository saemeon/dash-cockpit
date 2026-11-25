"""The palette's dialog: a header button, a searchable list in a modal, the shortcut Ctrl+K or Cmd+K, and the callbacks.

Opening the dialog lists the commands (``commands.commands``) for the state and the
page in force. Choosing one closes the dialog; the browser clicks or sets what the
command names, and a command with a function to run is run by the server, which
replaces the state store and raises ``ck-rev``.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import dash_mantine_components as dmc
from dash import Dash, Input, Output, State, dcc, no_update

from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.kit.patch import changes
from dash_cockpit.palette import commands as cmd
from dash_cockpit.shell.plugins import header_button

if TYPE_CHECKING:
    from dash_cockpit.shell.context import Cockpit

BUTTON = "ck-palette"
MODAL = "ck-palette-modal"
SELECT = "ck-palette-select"
#: The commands as the browser holds them (``commands.entries``).
ENTRIES = "ck-palette-entries"
#: The chosen command to run on the server: ``{"value", "n"}``.
RUN = "ck-palette-run"

#: In the index page: Ctrl+K or Cmd+K opens the dialog (and keeps the browser's own
#: use of the keys away); Escape in the list closes it (the list's always open
#: dropdown takes Escape before the modal sees it).
SHORTCUT = """<script>
document.addEventListener("keydown", function (e) {
  const dc = window.dash_clientside;
  if (!dc || !dc.set_props) { return; }
  if (e.key === "Escape" && e.target && e.target.id === "__SELECT__") {
    dc.set_props("__MODAL__", {opened: false});
    return;
  }
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || (e.key || "").toLowerCase() !== "k") { return; }
  e.preventDefault();
  dc.set_props("__MODAL__", {opened: true});
}, true);
</script>""".replace("__MODAL__", MODAL).replace("__SELECT__", SELECT)

#: In the browser: the header button opens the dialog.
OPEN = """
function (n) {
    return n ? true : window.dash_clientside.no_update;
}
"""

#: In the browser: the chosen command. The dialog closes and the choice is cleared;
#: then ``click`` clicks the component (found by its id as Dash writes it into the page;
#: one not in the page, as a closed menu's item, gets a new ``n_clicks``), ``set`` sets
#: the property, and ``run`` goes to the server (``RUN``).
CHOOSE = """
function (value, entries) {
    const dc = window.dash_clientside, nu = dc.no_update;
    if (!value) { return [nu, nu, nu]; }
    const e = (entries || []).find(function (x) { return x.value === value; });
    if (!e) { return [null, false, nu]; }
    function dom(id) {
        if (typeof id === "string") { return id; }
        return "{" + Object.keys(id).sort().map(function (k) { return JSON.stringify(k) + ":" + JSON.stringify(id[k]); }).join(",") + "}";
    }
    setTimeout(function () {
        if (e.click !== undefined) {
            const el = document.getElementById(dom(e.click));
            if (el) { el.click(); } else { dc.set_props(e.click, {n_clicks: Date.now()}); }
        } else if (e.set) {
            const props = {};
            props[e.set[1]] = e.set[2];
            dc.set_props(e.set[0], props);
        }
    }, 0);
    return [null, false, e.run ? {value: value, n: Date.now()} : nu];
}
"""


def button() -> dmc.Button:
    """Return the header's button that opens the palette."""
    return header_button(
        "Commands",
        "commands",
        id=BUTTON,
        variant="default",
        kbd="Ctrl K",
        title="Command palette (Ctrl+K, Cmd+K)",
    )


def dialog() -> dmc.Modal:
    """Return the palette's dialog: one searchable list, its list always open."""
    select = dmc.Select(
        id=SELECT,
        data=[],
        value=None,
        searchValue="",
        placeholder="Go to a page, run a command",
        searchable=True,
        clearable=False,
        dropdownOpened=True,
        selectFirstOptionOnChange=True,
        nothingFoundMessage="No command found",
        maxDropdownHeight=360,
        comboboxProps={"withinPortal": False},
        **{"aria-label": "Command"},
    )
    return dmc.Modal(
        [select, dmc.Box(h=380)],
        id=MODAL,
        opened=False,
        withCloseButton=False,
        size="lg",
        yOffset="10vh",
        **{"aria-label": "Command palette"},
    )


def register(app: Dash, cockpit: "Cockpit") -> None:
    """Register the palette's callbacks.

    Parameters
    ----------
    app
        The Dash app, its layout with ``button`` and ``dialog``.
    cockpit
        The app's context: its pages, tiles and plug-ins give the commands.
    """
    app.clientside_callback(
        OPEN,
        Output(MODAL, "opened", allow_duplicate=True),
        Input(BUTTON, "n_clicks"),
        prevent_initial_call=True,
    )

    @app.callback(
        Output(ENTRIES, "data"),
        Output(SELECT, "data"),
        Output(SELECT, "value"),
        Output(SELECT, "searchValue"),
        Input(MODAL, "opened"),
        State("ck-state", "data"),
        State("ck-url", "pathname"),
        prevent_initial_call=True,
    )
    def open_palette(
        opened: bool | None, state: CockpitState | None, pathname: str | None
    ) -> tuple:
        if not opened:
            return (no_update,) * 4
        found = cmd.commands(cockpit, state, pathname)
        return cmd.entries(found), cmd.data(found), None, ""

    app.clientside_callback(
        CHOOSE,
        Output(SELECT, "value", allow_duplicate=True),
        Output(MODAL, "opened", allow_duplicate=True),
        Output(RUN, "data"),
        Input(SELECT, "value"),
        State(ENTRIES, "data"),
        prevent_initial_call=True,
    )

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-rev", "data", allow_duplicate=True),
        Output("ck-notes", "children", allow_duplicate=True),
        Output("ck-landing", "data", allow_duplicate=True),
        Input(RUN, "data"),
        State("ck-state", "data"),
        State("ck-rev", "data"),
        State("ck-url", "pathname"),
        prevent_initial_call=True,
    )
    def run(
        chosen: dict | None,
        state: CockpitState | None,
        rev: int | None,
        pathname: str | None,
    ) -> tuple:
        if not chosen:
            return (no_update,) * 4
        new, note, lands = cmd.run(cockpit, state, pathname, chosen.get("value"))
        if new is None:
            return no_update, no_update, note, no_update
        return (
            changes(state, new) if state is not None else new,
            (rev or 0) + 1,
            note,
            {**lands, "n": (rev or 0) + 1} if lands else no_update,
        )


@dataclass(frozen=True)
class Plugin:
    """The command palette, for ``build(palette=...)`` (the shell's ``Plugin``).

    Parameters
    ----------
    extra
        A project's own commands: ``function(state) -> list of commands``
        (``palette.commands``); None: none.
    """

    extra: Callable[[CockpitState | None], Sequence] | None = None

    def head(self) -> str:
        """Return the HTML for the index page's head: the shortcut."""
        return SHORTCUT

    def header(self) -> list:
        """Return the header's button."""
        return [button()]

    def dialogs(self) -> list:
        """Return the dialog and its stores."""
        return [dialog(), dcc.Store(id=ENTRIES), dcc.Store(id=RUN)]

    def register(self, app: Dash, cockpit: "Cockpit") -> None:
        """Register the callbacks."""
        register(app, cockpit)

    def commands(self, state: CockpitState | None) -> list:
        """Return the project's own commands."""
        return list(self.extra(state)) if self.extra is not None else []


def plugin(commands: Callable | None = None) -> Plugin:
    """Return the command palette, for ``build(palette=...)``; ``commands``: a project's own, ``function(state) -> list of commands`` (``palette.commands``)."""
    if commands is not None and not callable(commands):
        raise TypeError(f"commands is a function of the state, not {commands!r}")
    return Plugin(commands)
