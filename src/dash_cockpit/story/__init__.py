"""Stories: steps of text with a figure or a cockpit tile, shown as you scroll or step.

The same steps make a Dash page (``app``, ``layout``; imports Dash) and one
self-contained HTML file (``to_html``; imports no Dash). Names are imported on first
use, so ``import dash_cockpit.story`` imports no Dash.
"""

import importlib as _importlib

# name -> module
_NAMES = {
    "Step": "dash_cockpit.story.core",
    "Tile": "dash_cockpit.story.core",
    "MODES": "dash_cockpit.story.core",
    "to_html": "dash_cockpit.story.html",
    "layout": "dash_cockpit.story.page",
    "app": "dash_cockpit.story.page",
}

__all__ = sorted(_NAMES)


def __getattr__(name: str) -> object:
    if name not in _NAMES:
        raise AttributeError(f"module 'dash_cockpit.story' has no attribute {name!r}")
    return getattr(_importlib.import_module(_NAMES[name]), name)
