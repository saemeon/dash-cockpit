"""dash-cockpit: a cockpit for compute backends, on Plotly Dash.

The root is lazy (PEP 562): a name is imported on first use, so
``import dash_cockpit.core`` imports no Dash.

- ``dash_cockpit.core``: controls, backends, elements, state and saved formats
  (standard library only);
- ``dash_cockpit.kit``: Dash components without Mantine;
- ``dash_cockpit.shell``: the Mantine app, ``build``;
- ``dash_cockpit.report``: reports from recipes, headless (extra ``report``);
- ``dash_cockpit.presets``: named presets and their dialog, a plug-in of the shell.
"""

import importlib as _importlib

# name -> module
_NAMES = {
    "build": "dash_cockpit.shell.app",
    "as_backend": "dash_cockpit.core.backend",
    "check_backend": "dash_cockpit.core.backend",
    "Backend": "dash_cockpit.core.backend",
    "View": "dash_cockpit.core.backend",
    "Group": "dash_cockpit.core.backend",
    "Lazy": "dash_cockpit.core.backend",
    "MenuItem": "dash_cockpit.core.backend",
    "Page": "dash_cockpit.core.pages",
    "Control": "dash_cockpit.core.controls",
    "build_report": "dash_cockpit.report",
}

__all__ = sorted([*_NAMES, "__version__"])


def __getattr__(name: str) -> object:
    if name == "__version__":
        from dash_cockpit._version import __version__

        return __version__
    if name not in _NAMES:
        raise AttributeError(f"module 'dash_cockpit' has no attribute {name!r}")
    value = getattr(_importlib.import_module(_NAMES[name]), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return __all__
