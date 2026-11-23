"""The layout grid as components (dash-snap-grid) and its callbacks: the "Edit layout" switch, and a move or resize written into the tiles' ``pos``."""

from collections.abc import Callable, Mapping, Sequence

import dash_mantine_components as dmc
from dash import Dash, Input, Output, State, dcc, html, no_update
from dash_snap_grid import Grid

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import index, is_group, span
from dash_cockpit.grid import layout

#: The ids of the grid, its "Edit layout" switch and the positions it was drawn with
#: (node -> ``[x, y, w, h]``); one grid per page, one page drawn at a time.
GRID = "ck-grid"
EDIT = "ck-grid-edit"
DRAWN = "ck-grid-drawn"
#: The prefix of a cell's id (the grid's ``i``): a cell's id is ``CELL + node id``.
CELL = "ck-cell-"
#: What a drag never starts on: inputs, buttons, links, menus, figures and the kit's
#: controls, so they keep working in edit mode.
CANCEL = "input,select,textarea,button,a,.js-plotly-plot,.dash-graph,.ck-control,.ck-menu,[role=slider],[role=menu]"
#: The CSS of the grid: a cell holds its tile at the cell's size, the tile's body
#: scrolls; in edit mode a dashed outline and a move cursor.
STYLE = """<style>
.ck-cell { height: 100%; }
.ck-cell > .ck-tile { height: 100% !important; min-height: 0 !important; box-sizing: border-box; }
.ck-cell > .ck-tile > :last-child { min-height: 0; overflow: auto; }
.ck-layout-grid-edit .ck-cell { outline: 1px dashed var(--mantine-primary-color-filled); outline-offset: 2px; border-radius: var(--mantine-radius-md); cursor: move; }
.ck-layout-grid .react-grid-placeholder { background: var(--mantine-primary-color-filled); border-radius: var(--mantine-radius-md); }
.ck-layout-grid .react-resizable-handle { z-index: 3; }
[data-mantine-color-scheme="dark"] .ck-layout-grid .react-resizable-handle::after { border-color: var(--mantine-color-text); }
</style>"""
#: In the browser: the switch's state into the grid (dragging and resizing on or off)
#: and its class (``ck-layout-grid-edit``).
EDITING = """
function (on) {
    const edit = !!on;
    return [edit, edit, edit ? "ck-layout-grid ck-layout-grid-edit" : "ck-layout-grid"];
}
"""


def _height(node: Mapping, backends: Mapping[str, Backend]) -> int | str:
    backend = backends.get(node.get("backend"))
    view = backend.views.get(node.get("view")) if backend is not None else None
    return view.height if view is not None else "auto"


def positions(
    state: CockpitState,
    node_ids: Sequence[str],
    backends: Mapping[str, Backend],
    *,
    template: Sequence[Sequence[str]] | None = None,
    areas: Mapping[str, str] | None = None,
) -> dict[str, list[int]]:
    """Return the positions of a page's tiles in force: each tile's ``pos``, else from the template (the tiles in its areas) or the tiles' spans.

    Parameters
    ----------
    state
        The cockpit state.
    node_ids
        The ids of the page's tiles.
    backends
        The backends, by id.
    template
        The page's layout template; None: the tiles in reading order by span.
    areas
        Each tile's area of the template, by node id; a tile of no area follows by
        span, below.
    """
    nodes = index(state)
    tiles = [nodes[n] for n in node_ids if n in nodes and not is_group(nodes[n])]
    heights = {n["id"]: _height(n, backends) for n in tiles}
    placed = [(n["id"], (areas or {}).get(n["id"])) for n in tiles] if template else []
    in_template = (
        layout.from_template(template, [(n, a) for n, a in placed if a], heights)
        if template
        else {}
    )
    rest = layout.from_spans(
        [
            (n["id"], span(n, backends), heights[n["id"]])
            for n in tiles
            if n["id"] not in in_template
        ]
    )
    below = max((y + h for _, y, _, h in in_template.values()), default=0)
    defaults = {
        n["id"]: in_template.get(n["id"]) or _moved(rest[n["id"]], below) for n in tiles
    }
    return layout.positions({n["id"]: n.get("pos") for n in tiles}, defaults)


def _moved(pos: list[int], below: int) -> list[int]:
    x, y, w, h = pos
    return [x, y + below, w, h]


def page(
    state: CockpitState,
    node_ids: Sequence[str],
    backends: Mapping[str, Backend],
    *,
    tile: Callable,
    template: Sequence[Sequence[str]] | None = None,
    areas: Mapping[str, str] | None = None,
) -> list:
    """Return a page's tiles in the layout grid, locked, under an "Edit layout" switch.

    Parameters
    ----------
    state
        The cockpit state.
    node_ids
        The ids of the page's tiles.
    backends
        The backends, by id.
    tile
        ``tile(state, node, backends)``: a tile's frame (``shell.tile.tile``).
    template, areas
        The page's layout template and its tiles' areas (``positions``).
    """
    nodes = index(state)
    found = positions(state, node_ids, backends, template=template, areas=areas)
    cells = [
        html.Div(tile(state, nodes[n], backends), id=CELL + n, className="ck-cell")
        for n in found
    ]
    items = [
        {"i": CELL + n, "x": x, "y": y, "w": w, "h": h, "minW": 1, "minH": 2}
        for n, (x, y, w, h) in found.items()
    ]
    grid = Grid(
        cells, id=GRID, layout=items, cols=layout.COLUMNS, rowHeight=layout.ROW_HEIGHT, margin=[layout.MARGIN, layout.MARGIN],
        containerPadding=[0, 0], compactType="vertical", isDraggable=False, isResizable=False, draggableCancel=CANCEL,
    )  # fmt: skip
    switch = dmc.Switch(id=EDIT, label="Edit layout", checked=False, size="xs", mb="xs")
    drawn = [
        switch,
        dcc.Store(id=DRAWN, data=found),
        html.Div(grid, id=GRID + "-box", className="ck-layout-grid"),
    ]
    return drawn


def register(app: Dash) -> None:
    """Register the grid's callbacks: the switch locks and unlocks the grid (clientside); a move or resize writes the tiles' ``pos`` into the state store."""
    app.clientside_callback(
        EDITING,
        Output(GRID, "isDraggable"),
        Output(GRID, "isResizable"),
        Output(GRID + "-box", "className"),
        Input(EDIT, "checked"),
    )

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Input(GRID, "layout"),
        State(DRAWN, "data"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def moved(
        items: list | None, drawn: dict | None, state: CockpitState | None
    ) -> object:
        if state is None or not isinstance(drawn, dict):
            return no_update
        nodes = index(state)
        # in force: a tile's pos once written, else the position it was drawn with
        held = {
            n: layout.clamp(nodes[n]["pos"]) if "pos" in nodes.get(n, {}) else pos
            for n, pos in drawn.items()
            if n in nodes
        }
        named = [
            {**i, "i": i["i"].removeprefix(CELL)}
            for i in items or []
            if isinstance(i, dict) and isinstance(i.get("i"), str)
        ]
        if not layout.changed(named, held):
            return no_update
        # once one tile moves, every tile of the grid holds its place: a link reproduces the page
        changes = layout.changed(named, {n: nodes[n].get("pos") or [] for n in held})
        written = {
            **state,
            "nodes": [
                {**n, "pos": changes[n["id"]]} if n["id"] in changes else n
                for n in state["nodes"]
            ],
        }
        return written
