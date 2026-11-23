"""The hook of the optional layout grid (``dash_cockpit.grid``): a page named in ``build(grid=[...])`` drawn by it, else as without it with a note."""

import importlib
from collections.abc import Callable, Mapping, Sequence

import dash_mantine_components as dmc

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.state import State

#: The note on a grid page when the plug-in cannot be imported.
MISSING = "The layout grid is not installed (pip install dash-cockpit[grid]): the page is drawn in its usual layout."


def plugin() -> object:
    """Return the grid plug-in (``dash_cockpit.grid``), or None when it (or dash-snap-grid) cannot be imported."""
    try:
        return importlib.import_module("dash_cockpit.grid")
    except ImportError:
        return None


def draw(
    state: State,
    node_ids: Sequence[str],
    backends: Mapping[str, Backend],
    *,
    tile: Callable,
    template: Sequence[Sequence[str]] | None = None,
    areas: Mapping[str, str] | None = None,
) -> list | None:
    """Return a page's tiles in the layout grid; None when the plug-in is not available (``MISSING``).

    Parameters
    ----------
    state
        The cockpit state.
    node_ids
        The ids of the page's tiles.
    backends
        The backends, by id.
    tile
        ``tile(state, node, backends)``: a tile's frame.
    template, areas
        The page's layout template and its tiles' areas: the tiles' first places.
    """
    found = plugin()
    if found is None:
        return None
    return found.draw.page(
        state, node_ids, backends, tile=tile, template=template, areas=areas
    )


def missing() -> list:
    """Return the note drawn on a grid page without the plug-in."""
    return [dmc.Alert(MISSING, color="gray", mb="md")]
