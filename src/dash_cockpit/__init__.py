"""dash-cockpit: a cockpit for compute backends, on Plotly Dash.

The root is lazy (PEP 562): a name is imported on first use, so
``import dash_cockpit.core`` imports no Dash.

- ``dash_cockpit.core``: controls, backends, elements, state and saved formats
  (standard library only);
- ``dash_cockpit.kit``: Dash components without Mantine;
- ``dash_cockpit.shell``: the Mantine app, ``build``.

The names of the earlier card-based design (``CockpitApp``, ``Card``, ...) still work
from the root until their modules are removed.
"""

import importlib as _importlib
import os as _os

# name -> module
_NAMES = {
    "build": "dash_cockpit.shell.app",
    "as_backend": "dash_cockpit.core.backend",
    "check_backend": "dash_cockpit.core.backend",
    "Backend": "dash_cockpit.core.backend",
    "View": "dash_cockpit.core.backend",
    "Group": "dash_cockpit.core.backend",
    "Control": "dash_cockpit.core.controls",
}

# earlier design: name -> module (removed with their modules)
_OLD = {
    "CockpitApp": "dash_cockpit._app",
    "Card": "dash_cockpit._card",
    "CardMeta": "dash_cockpit._card",
    "RenderContext": "dash_cockpit._card",
    "CardExportEntry": "dash_cockpit._export",
    "ChartCard": "dash_cockpit._export",
    "DocumentCard": "dash_cockpit._export",
    "ExportBackend": "dash_cockpit._export",
    "PageExportData": "dash_cockpit._export",
    "TabularCard": "dash_cockpit._export",
    "build_page_export_data": "dash_cockpit._export",
    "classify_card": "dash_cockpit._export",
    "export_page": "dash_cockpit._export",
    "CARD_NO_DRAG_CLASS": "dash_cockpit._packing",
    "ConfiguratorPage": "dash_cockpit._page",
    "Page": "dash_cockpit._page",
    "TeamPage": "dash_cockpit._page",
    "UserPage": "dash_cockpit._page",
    "DefaultSaveGroupProvider": "dash_cockpit._presets",
    "InMemoryPresetStore": "dash_cockpit._presets",
    "LocalFilePresetStore": "dash_cockpit._presets",
    "Preset": "dash_cockpit._presets",
    "PresetStore": "dash_cockpit._presets",
    "VisibleGroupsProvider": "dash_cockpit._presets",
    "WritableGroupsProvider": "dash_cockpit._presets",
    "CardRegistry": "dash_cockpit._registry",
    "RegistryError": "dash_cockpit._registry",
    "CardTemplate": "dash_cockpit._template",
    "ParameterSpec": "dash_cockpit._template",
    "TemplateMeta": "dash_cockpit._template",
    "card_id_for": "dash_cockpit._template",
    "fanout_params": "dash_cockpit._template",
}

__all__ = sorted([*_NAMES, *_OLD, "__version__"])


def __getattr__(name: str) -> object:
    if name == "__version__":
        from dash_cockpit._version import __version__

        return __version__
    if name in _OLD:
        # the earlier grid (dash-snap-grid) needs React 18.2, set before Dash is imported
        _os.environ.setdefault("REACT_VERSION", "18.2.0")
        module = _OLD[name]
    elif name in _NAMES:
        module = _NAMES[name]
    else:
        raise AttributeError(f"module 'dash_cockpit' has no attribute {name!r}")
    value = getattr(_importlib.import_module(module), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return __all__
