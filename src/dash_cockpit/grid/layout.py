"""Positions of tiles in the layout grid, ``[x, y, w, h]`` in cells: from a node's ``pos``, else from the page's template or the tiles' spans.

Standard library and the core only.
"""

import math
from collections.abc import Mapping, Sequence

from dash_cockpit.core.state import is_pos

#: The grid's columns.
COLUMNS = 12
#: The height of one row of cells and the gap between cells, in pixels.
ROW_HEIGHT = 24
MARGIN = 16
#: The rows of a tile of height ``auto`` and ``tall`` (``View.height``).
ROWS = {"auto": 11, "tall": 15}
#: The columns of a tile of each span (``View.span``): three tiles of span 1 to a row.
SPAN_COLUMNS = {1: 4, 2: 8, "full": COLUMNS}

Pos = list[int]


def rows_of(height: int | str) -> int:
    """Return the rows of cells a tile of a height takes: ``ROWS`` for a named height, enough rows for its pixels."""
    if isinstance(height, int) and not isinstance(height, bool):
        return max(1, math.ceil((height + MARGIN) / (ROW_HEIGHT + MARGIN)))
    return ROWS.get(height, ROWS["auto"])


def clamp(pos: Sequence[int]) -> Pos:
    """Return a position within the grid's columns: as wide as the grid at most, moved left to fit."""
    x, y, w, h = pos
    w = min(w, COLUMNS)
    return [min(x, COLUMNS - w), y, w, h]


def from_template(
    rows: Sequence[Sequence[str]],
    placed: Sequence[tuple[str, str]],
    heights: Mapping[str, int | str],
) -> dict[str, Pos]:
    """Return the positions of tiles placed in the areas of a layout template.

    The template's columns are spread over the grid's; each row of the template is as
    tall as its tallest tile that lies in that row alone (``auto`` without one).

    Parameters
    ----------
    rows
        The template's rows of area names.
    placed
        ``(node id, area)`` of each tile.
    heights
        Each tile's height (``View.height``), by node id.
    """
    n_rows, n_cols = len(rows), len(rows[0])
    by_area = {area: node for node, area in placed}
    cells: dict[str, tuple[int, int, int, int]] = {}
    for r, row in enumerate(rows):
        for c, area in enumerate(row):
            if area in by_area:
                r0, c0, r1, c1 = cells.get(area, (r, c, r, c))
                cells[area] = (min(r0, r), min(c0, c), max(r1, r), max(c1, c))
    tall = [ROWS["auto"]] * n_rows
    for area, (r0, _, r1, _) in cells.items():
        if r0 == r1:
            tall[r0] = max(tall[r0], rows_of(heights.get(by_area[area], "auto")))
    tops = [sum(tall[:r]) for r in range(n_rows + 1)]
    found = {}
    for area, (r0, c0, r1, c1) in cells.items():
        x = c0 * COLUMNS // n_cols
        found[by_area[area]] = [
            x,
            tops[r0],
            (c1 + 1) * COLUMNS // n_cols - x,
            tops[r1 + 1] - tops[r0],
        ]
    return found


def from_spans(tiles: Sequence[tuple[str, int | str, int | str]]) -> dict[str, Pos]:
    """Return the positions of tiles in reading order, left to right and wrapped, each as wide as its span (``SPAN_COLUMNS``).

    Parameters
    ----------
    tiles
        ``(node id, span, height)`` of each tile.
    """
    found, x, y, tallest = {}, 0, 0, 0
    for node, span, height in tiles:
        w, h = SPAN_COLUMNS.get(span, SPAN_COLUMNS[1]), rows_of(height)
        if x + w > COLUMNS:
            x, y, tallest = 0, y + tallest, 0
        found[node] = [x, y, w, h]
        x, tallest = x + w, max(tallest, h)
    return found


def positions(
    saved: Mapping[str, object], defaults: Mapping[str, Pos]
) -> dict[str, Pos]:
    """Return every tile's position: its saved one (clamped), else its default, the defaults moved below the saved ones.

    Parameters
    ----------
    saved
        The tiles' ``pos`` by node id (a value that is no position is not used).
    defaults
        Every tile's default position, by node id, in order.
    """
    kept = {
        node: clamp(pos)
        for node, pos in saved.items()
        if node in defaults and is_pos(pos)
    }
    below = max((y + h for _, y, _, h in kept.values()), default=0)
    found = {
        node: kept.get(node) or [x, y + below, w, h]
        for node, (x, y, w, h) in defaults.items()
    }
    return found


def changed(layout: object, drawn: Mapping[str, Pos]) -> dict[str, Pos]:
    """Return the positions of the grid's layout (``[{"i", "x", "y", "w", "h"}, ...]``) that differ from the drawn ones, by node id; items of other nodes or not positions are left out.

    Parameters
    ----------
    layout
        The grid's ``layout`` as the browser sends it; ``i`` is the node id.
    drawn
        The positions in force, by node id.
    """
    found = {}
    for item in layout if isinstance(layout, list) else []:
        if not isinstance(item, Mapping) or item.get("i") not in drawn:
            continue
        pos = [item.get(k) for k in ("x", "y", "w", "h")]
        if is_pos(pos) and clamp(pos) != drawn[item["i"]]:
            found[item["i"]] = clamp(pos)
    return found
