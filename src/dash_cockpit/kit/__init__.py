"""The kit: Dash components without Mantine, for controls and elements, and the id shape."""

from dash_cockpit.kit.components import (
    COMPONENTS,
    control_box,
    from_component,
    to_component,
)
from dash_cockpit.kit.ids import ROLES, TYPE, cid, pattern
from dash_cockpit.kit.renderers import RENDERERS, render, render_elements, with_kinds

__all__ = [
    "COMPONENTS",
    "RENDERERS",
    "ROLES",
    "TYPE",
    "cid",
    "control_box",
    "from_component",
    "pattern",
    "render",
    "render_elements",
    "to_component",
    "with_kinds",
]
