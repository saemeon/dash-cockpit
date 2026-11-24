"""The layout grid, an optional plug-in (extra ``grid``, dash-snap-grid): a page's tiles moved and resized in edit mode, their places kept in the tiles' ``pos``.

``build(grid=grid.plugin(["board"]))`` draws the named pages with ``draw.page`` and
registers ``draw.register``. Without dash-snap-grid, such a page is drawn as without
the grid, with a note (``MISSING``). ``layout`` imports no Dash; ``draw`` imports
dash-snap-grid, on first use. Remove the plug-in: delete this folder, ``tests/grid/``,
the extra and the ``grid=`` option.
"""

import importlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import ModuleType
from typing import TYPE_CHECKING

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.state import State
from dash_cockpit.grid import layout

if TYPE_CHECKING:
    from dash import Dash

    from dash_cockpit.shell.context import Cockpit

__all__ = ["MISSING", "Plugin", "available", "draw", "layout", "plugin"]

#: The note on a grid page when dash-snap-grid cannot be imported.
MISSING = "The layout grid is not installed (pip install dash-cockpit[grid]): the page is drawn in its usual layout."


def _draw() -> ModuleType | None:
    try:
        return importlib.import_module("dash_cockpit.grid.draw")
    except ImportError:
        return None


def available() -> bool:
    """Return whether the grid can be drawn here (dash-snap-grid is installed)."""
    return _draw() is not None


@dataclass(frozen=True)
class Plugin:
    """The layout grid over some pages, for ``build(grid=...)`` (the shell's ``GridPlugin``).

    Parameters
    ----------
    pages
        The pages drawn in the grid: app page ids, or without app pages top-level
        group node ids.
    """

    pages: frozenset[str]
    #: The note on its pages when dash-snap-grid is missing.
    unavailable: str = MISSING

    def head(self) -> str:
        """Return the grid's CSS ("" without dash-snap-grid)."""
        found = _draw()
        return found.STYLE if found is not None else ""

    def header(self) -> list:
        """Return the header's components: none."""
        return []

    def dialogs(self) -> list:
        """Return the dialogs: none."""
        return []

    def register(self, app: "Dash", cockpit: "Cockpit") -> None:
        """Register the grid's callbacks (none without dash-snap-grid)."""
        found = _draw()
        if found is not None:
            found.register(app)

    def draw(
        self,
        state: State,
        node_ids: Sequence[str],
        backends: Mapping[str, Backend],
        *,
        tile: Callable,
        template: Sequence[Sequence[str]] | None = None,
        areas: Mapping[str, str] | None = None,
    ) -> list | None:
        """Return a page's tiles in the grid (``draw.page``); None without dash-snap-grid."""
        found = _draw()
        if found is None:
            return None
        return found.page(
            state, node_ids, backends, tile=tile, template=template, areas=areas
        )


def plugin(pages: Sequence[str]) -> Plugin:
    """Return the layout grid over some pages, for ``build(grid=...)``.

    Raises ``ValueError`` when ``pages`` is not a list of page ids.
    """
    if isinstance(pages, str) or not all(isinstance(p, str) for p in pages):
        raise ValueError(f"grid.plugin takes a list of page ids, not {pages!r}")
    return Plugin(frozenset(pages))


def __getattr__(name: str) -> object:
    if name == "draw":
        return importlib.import_module("dash_cockpit.grid.draw")
    raise AttributeError(f"module 'dash_cockpit.grid' has no attribute {name!r}")
