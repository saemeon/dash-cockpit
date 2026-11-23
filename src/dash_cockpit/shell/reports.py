"""The "Report" action: a dialog to pick tiles, a title and a format, and the file it downloads (server-side).

Shown only when dash-reportbuilder is installed (the extra ``report``); ``dash_cockpit.report``
is imported inside the functions.
"""

import base64
import importlib.util
import logging
from collections.abc import Mapping

import dash_mantine_components as dmc

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.state import State, index, pages
from dash_cockpit.shell import frame
from dash_cockpit.shell.export import Renderers, slug

logger = logging.getLogger("dash_cockpit")


def available() -> dict[str, str] | None:
    """Return the report formats available here, by extension; None without dash-reportbuilder."""
    if importlib.util.find_spec("dash_reportbuilder") is None:
        return None
    from dash_cockpit import report

    return report.formats()


def button() -> dmc.Button:
    """Return the header's "Report" button."""
    return dmc.Button("Report", id="ck-report", n_clicks=0, variant="light", size="xs")


def dialog(formats: Mapping[str, str]) -> dmc.Modal:
    """Return the report dialog: a title, the tiles to include, a format and "Download"."""
    choices = [{"value": key, "label": label} for key, label in formats.items()]
    body = [
        dmc.TextInput(id="ck-report-title", label="Title", value=""),
        dmc.CheckboxGroup(
            id="ck-report-tiles",
            label="Tiles, in this order",
            value=[],
            children=[],
            mt="sm",
        ),
        dmc.SegmentedControl(
            id="ck-report-fmt",
            data=choices,
            value=choices[0]["value"] if choices else None,
            mt="md",
        ),
        dmc.Group(
            [dmc.Button("Download", id="ck-report-go", n_clicks=0)],
            justify="flex-end",
            mt="md",
        ),
    ]
    return dmc.Modal(
        body, id="ck-report-modal", title="Report", opened=False, size="lg"
    )


def tiles(state: State, backends: Mapping[str, Backend]) -> list[tuple[str, str]]:
    """Return every tile as ``(id, label)``, page by page in reading order, the label the page's title, then U+203A (single right-pointing angle quotation mark), then the tile's title."""
    from dash_cockpit import report

    nodes, found, seen = index(state), [], set()
    for page in pages(state) or [None]:
        prefix = frame.title(page, backends) + " › " if page else ""  # noqa: RUF001 - the separator users see in the report dialog
        for node_id in report.tiles(state, page["id"] if page else None):
            if node_id not in seen:
                seen.add(node_id)
                found.append((node_id, prefix + frame.title(nodes[node_id], backends)))
    return found


def checkboxes(state: State, backends: Mapping[str, Backend]) -> dmc.Stack:
    """Return a checkbox per tile."""
    return dmc.Stack(
        [
            dmc.Checkbox(label=label, value=node_id)
            for node_id, label in tiles(state, backends)
        ],
        gap=4,
        mt=4,
    )


def page_tiles(state: State, page: str | None) -> list[str]:
    """Return the tiles a report of a page holds by default: the page's, in reading order."""
    from dash_cockpit import report

    return report.tiles(state, page)


def download(
    state: State,
    chosen: list[str],
    fmt: str,
    title: str,
    backends: Mapping[str, Backend],
    renderers: Renderers,
) -> tuple[dict | None, str]:
    """Return the ``dcc.Download`` data of a report of the chosen tiles (in the dialog's order), and a note."""
    from dash_cockpit import report

    wanted = set(chosen or [])
    order = [node_id for node_id, _ in tiles(state, backends) if node_id in wanted]
    if not order:
        return None, "Report: no tile chosen."
    name = title or "Report"
    try:
        recipe = report.recipe(state, backends, order, title=name)
        data = report.build_report(recipe, backends, fmt=fmt, renderers=renderers)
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
