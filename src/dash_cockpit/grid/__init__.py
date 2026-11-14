"""The layout grid, an optional plug-in (extra ``grid``, dash-snap-grid): a page's tiles moved and resized in edit mode, their places kept in the tiles' ``pos``.

The shell draws a page named in ``build(grid=[...])`` with ``draw.page`` and registers
``draw.register``; without this package (or dash-snap-grid) such a page is drawn as
without the grid, with a note. Remove the plug-in: delete this folder, ``tests/grid/``,
the extra, and the shell's hook (``shell/grid_hook.py`` and the ``grid=`` option).
"""

import dash_snap_grid  # noqa: F401 - without it, the plug-in is not available

from dash_cockpit.grid import draw, layout

__all__ = ["draw", "layout"]
