"""The "Report" plug-in: a header button, a dialog to pick tiles, a title and a format, and the file it downloads (server-side).

``build(report=report.plugin())`` puts the button in the header, the dialog and its
download at the layout's root, and registers the callbacks. The callbacks read the
state store ``ck-state`` and write the report with ``dash_cockpit.report``.
"""

import base64
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

import dash_mantine_components as dmc
from dash import Dash, Input, Output, State, dcc, no_update

from dash_cockpit import report
from dash_cockpit.core.backend import Backend
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import index
from dash_cockpit.shell.context import Cockpit
from dash_cockpit.shell.export import Exporters, slug
from dash_cockpit.shell.plugins import header_button

logger = logging.getLogger("dash_cockpit")

BUTTON = "ck-report"
MODAL = "ck-report-modal"
TITLE = "ck-report-title"
TILES = "ck-report-tiles"
FORMAT = "ck-report-fmt"
GO = "ck-report-go"
FILE = "ck-report-file"


def button() -> dmc.Button:
    """Return the header's "Report" button."""
    return header_button("Report", "report", id=BUTTON)


def dialog(formats: Mapping[str, str]) -> dmc.Modal:
    """Return the report dialog: a title, the tiles to include, a format and "Download"."""
    choices = [{"value": key, "label": label} for key, label in formats.items()]
    body = [
        dmc.TextInput(id=TITLE, label="Title", value=""),
        dmc.CheckboxGroup(
            id=TILES, label="Tiles, in this order", value=[], children=[], mt="sm"
        ),
        dmc.SegmentedControl(
            id=FORMAT,
            data=choices,
            value=choices[0]["value"] if choices else None,
            mt="md",
        ),
        dmc.Group(
            [dmc.Button("Download", id=GO, n_clicks=0)], justify="flex-end", mt="md"
        ),
    ]
    return dmc.Modal(body, id=MODAL, title="Report", opened=False, size="lg")


def tiles(state: CockpitState, cockpit: Cockpit) -> list[tuple[str, str]]:
    """Return every tile once as ``(id, label)``, page by page (``Cockpit.pages``: an app page's tiles in the order of its areas, a group page's in reading order), the label the page's label, then U+203A (single right-pointing angle quotation mark), then the tile's title; the tiles no page holds last, by their title alone."""
    nodes, found, seen = index(state), [], set()
    for page in [*cockpit.pages(state), None]:
        prefix = page.label + " › " if page is not None else ""  # noqa: RUF001 - the separator users see in the report dialog
        for node_id in cockpit.page_tiles(state, page):
            if node_id not in seen:
                seen.add(node_id)
                found.append((node_id, prefix + cockpit.title(nodes[node_id])))
    return found


def checkboxes(state: CockpitState, cockpit: Cockpit) -> dmc.Stack:
    """Return a checkbox per tile."""
    return dmc.Stack(
        [
            dmc.Checkbox(label=label, value=node_id)
            for node_id, label in tiles(state, cockpit)
        ],
        gap=4,
        mt=4,
    )


def download(
    state: CockpitState,
    chosen: list[str],
    fmt: str,
    title: str,
    cockpit: Cockpit,
    *,
    kinds: Mapping[str, Callable] | None = None,
) -> tuple[dict | None, str]:
    """Return the ``dcc.Download`` data of a report of the chosen tiles (in the dialog's order), and a note; ``kinds``: the project's element kinds in reports (``report.build_report``)."""
    backends: Mapping[str, Backend] = cockpit.backends
    exporters: Exporters = cockpit.options.exporters
    wanted = set(chosen or [])
    order = [node_id for node_id, _ in tiles(state, cockpit) if node_id in wanted]
    if not order:
        return None, "Report: no tile chosen."
    name = title or "Report"
    try:
        recipe = report.recipe(state, backends, order, title=name)
        data = report.build_report(
            recipe, backends, fmt=fmt, renderers=exporters, kinds=kinds
        )
    except Exception as error:
        logger.exception("report failed: format=%s tiles=%s", fmt, order)
        return (
            None,
            f"Report: could not be written ({type(error).__name__}, see the log).",
        )
    found = {
        "content": base64.b64encode(data).decode(),
        "filename": f"{slug(name)}.{fmt}",
        "base64": True,
    }
    return found, ""


def register(
    app: Dash, cockpit: Cockpit, *, kinds: Mapping[str, Callable] | None = None
) -> None:
    """Register the dialog's callbacks: "Report" opens it with every tile, the page's checked; "Download" writes the file (``kinds``: the project's element kinds in reports)."""

    @app.callback(
        Output(MODAL, "opened"),
        Output(TILES, "children"),
        Output(TILES, "value"),
        Output(TITLE, "value"),
        Input(BUTTON, "n_clicks"),
        State("ck-state", "data"),
        State("ck-url", "pathname"),
        prevent_initial_call=True,
    )
    def open_report(
        n: int | None, state: CockpitState | None, pathname: str | None
    ) -> tuple:
        if not n or state is None:
            return no_update, no_update, no_update, no_update
        page = cockpit.page(state, pathname)
        return (
            True,
            checkboxes(state, cockpit),
            cockpit.page_tiles(state, page),
            page.label if page is not None else "Report",
        )

    @app.callback(
        Output(FILE, "data"),
        Output("ck-notes", "children", allow_duplicate=True),
        Output(MODAL, "opened", allow_duplicate=True),
        Input(GO, "n_clicks"),
        State("ck-state", "data"),
        State(TILES, "value"),
        State(FORMAT, "value"),
        State(TITLE, "value"),
        prevent_initial_call=True,
    )
    def build_report(
        n: int | None,
        state: CockpitState | None,
        chosen: list | None,
        fmt: str | None,
        title: str | None,
    ) -> tuple:
        if not n or state is None or not fmt:
            return no_update, no_update, no_update
        found, note = download(
            state, chosen or [], fmt, (title or "")[:200], cockpit, kinds=kinds
        )
        return (found if found is not None else no_update), note, found is None


@dataclass(frozen=True)
class Plugin:
    """The report dialog, for ``build(report=...)`` (the shell's ``Plugin``).

    Parameters
    ----------
    formats
        The formats offered, label by extension (``report.formats``).
    kinds
        A project's element kinds in reports: ``kind -> function(element) -> list of
        dash-reportbuilder elements`` (``report.build_report``).
    """

    formats: Mapping[str, str]
    kinds: Mapping[str, Callable] = field(default_factory=dict)

    def head(self) -> str:
        """Return the HTML for the index page's head: none."""
        return ""

    def header(self) -> list:
        """Return the header's "Report" button."""
        return [button()]

    def dialogs(self) -> list:
        """Return the dialog and its download."""
        return [dialog(self.formats), dcc.Download(id=FILE)]

    def register(self, app: Dash, cockpit: Cockpit) -> None:
        """Register the callbacks."""
        register(app, cockpit, kinds=self.kinds)

    def commands(self, state: object) -> list[dict]:
        """Return the command palette's commands (``palette.commands``): open the dialog."""
        return [
            {
                "value": "report:open",
                "label": "Report…",
                "group": "Actions",
                "click": BUTTON,
            }
        ]


def plugin(kinds: Mapping[str, Callable] | None = None) -> Plugin:
    """Return the report dialog over the formats available here, for ``build(report=...)``; ``kinds``: a project's element kinds in reports (``report.build_report``)."""
    return Plugin(report.formats(), dict(kinds or {}))
