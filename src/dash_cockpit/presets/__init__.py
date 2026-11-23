"""Named presets, an optional plug-in: pinned states kept by group and name, and a dialog to save, load and delete them.

``store`` and ``actions`` import no Dash; ``ui`` (``plugin``) does, on first use.
Use: ``build(..., presets=presets.plugin(presets.FileStore("presets")))``. Remove the
plug-in: delete this folder, ``tests/presets/`` and the shell's ``presets=`` option.
"""

import importlib as _importlib

from dash_cockpit.presets import actions, store
from dash_cockpit.presets.store import FileStore, MemoryStore, Store, safe_name

__all__ = [
    "FileStore",
    "MemoryStore",
    "Plugin",
    "Store",
    "actions",
    "plugin",
    "safe_name",
    "store",
    "ui",
]


def __getattr__(name: str) -> object:
    if name == "ui":
        return _importlib.import_module("dash_cockpit.presets.ui")
    if name in ("plugin", "Plugin"):
        return getattr(_importlib.import_module("dash_cockpit.presets.ui"), name)
    raise AttributeError(f"module 'dash_cockpit.presets' has no attribute {name!r}")
