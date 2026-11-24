"""The kit: Dash components without Mantine, for controls and elements, and the id shape."""

from dash_cockpit.kit.components import (
    COMPONENTS,
    control_box,
    from_component,
    info_mark,
    to_component,
)
from dash_cockpit.kit.ids import ON, ROLES, TYPE, cid, part, pattern
from dash_cockpit.kit.parts import button, slider
from dash_cockpit.kit.renderers import RENDERERS, render, render_elements, with_kinds

__all__ = [
    "COMPONENTS",
    "ON",
    "RENDERERS",
    "ROLES",
    "TYPE",
    "button",
    "cid",
    "control_box",
    "from_component",
    "info_mark",
    "part",
    "pattern",
    "render",
    "render_elements",
    "slider",
    "to_component",
    "with_kinds",
]
