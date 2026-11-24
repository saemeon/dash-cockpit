"""The command palette, an optional plug-in: a dialog that searches the pages, the current page's tile settings, the shell's actions and the plug-ins' commands, opened with Ctrl+K or Cmd+K.

``commands`` makes and checks the commands; ``ui`` (``plugin``) is the dialog and its
callbacks. Use: ``build(..., palette=palette.plugin())``. A plug-in adds commands with a
method ``commands(state)`` (``commands.checked`` names the keys of a command).
"""

import importlib as _importlib

__all__ = ["Plugin", "commands", "plugin", "ui"]


def __getattr__(name: str) -> object:
    if name in ("commands", "ui"):
        return _importlib.import_module(f"dash_cockpit.palette.{name}")
    if name in ("plugin", "Plugin"):
        return getattr(_importlib.import_module("dash_cockpit.palette.ui"), name)
    raise AttributeError(f"module 'dash_cockpit.palette' has no attribute {name!r}")
