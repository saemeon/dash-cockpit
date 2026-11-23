"""The component of each kind of control, in Dash core components (no Mantine).

``COMPONENTS[kind](control, id, value)`` returns a component whose ``value`` (an
action's: ``n_clicks``) holds the control's value as ``to_component`` writes it;
``from_component`` reads it back for coercion.
"""

import json
import types
from collections.abc import Callable, Mapping

from dash import dcc, html

from dash_cockpit.core.controls import Control, Value, default, options
from dash_cockpit.kit.ids import cid


def _options(control: Control) -> list[dict]:
    return [{"label": label, "value": value} for value, label in options(control)]


def _select(control: Control, id_: dict, value: object) -> object:
    return dcc.Dropdown(_options(control), value, id=id_, clearable=False)


def _multiselect(control: Control, id_: dict, value: object) -> object:
    return dcc.Dropdown(
        _options(control), list(value or []), id=id_, multi=True, clearable=False
    )


def _radio(control: Control, id_: dict, value: object) -> object:
    return dcc.RadioItems(_options(control), value, id=id_)


def _checklist(control: Control, id_: dict, value: object) -> object:
    return dcc.Checklist(_options(control), list(value or []), id=id_)


def _switch(control: Control, id_: dict, value: object) -> object:
    return dcc.Checklist(
        [{"label": control.label, "value": True}], list(value or []), id=id_
    )


def _marks(control: Control) -> dict | None:
    return {k: str(v) for k, v in control.marks.items()} if control.marks else None


def _slider(control: Control, id_: dict, value: object) -> object:
    # sent when the handle is released (or while it moves, updatemode "drag")
    return dcc.Slider(
        control.min, control.max, control.step, value=value, marks=_marks(control), id=id_,
        updatemode=control.updatemode, tooltip={"placement": "bottom"},
    )  # fmt: skip


def _range(control: Control, id_: dict, value: object) -> object:
    return dcc.RangeSlider(
        control.min, control.max, control.step, value=list(value or []), marks=_marks(control),
        allowCross=False, id=id_, updatemode=control.updatemode, tooltip={"placement": "bottom"},
    )  # fmt: skip


def _number(control: Control, id_: dict, value: object) -> object:
    # sent on Enter or leaving the field, not on every keystroke
    return dcc.Input(
        type="number",
        value=value,
        min=control.min,
        max=control.max,
        step=control.step,
        id=id_,
        debounce=True,
    )


def _action(control: Control, id_: dict, value: object) -> object:
    return html.Button(control.label, id=id_, n_clicks=0, type="button")


def _json(control: Control, id_: dict, value: object) -> object:
    # read only: its value is written by events, never typed
    style = {
        "width": "100%",
        "fontFamily": "monospace",
        "fontSize": "0.8em",
        "resize": "vertical",
    }
    return dcc.Textarea(value=value, id=id_, readOnly=True, rows=3, style=style)


def _ref(control: Control, id_: dict, value: object) -> object:
    # the choices come with the control (the shell fills its options from the state)
    return dcc.Dropdown(
        [{"label": "None", "value": ""}, *_options(control)],
        value or "",
        id=id_,
        clearable=False,
    )


#: The component of each kind: ``(control, id, value) -> component``. Read-only.
COMPONENTS: Mapping[str, Callable[[Control, dict, object], object]] = (
    types.MappingProxyType(
        {
            "select": _select,
            "multiselect": _multiselect,
            "radio": _radio,
            "checklist": _checklist,
            "switch": _switch,
            "slider": _slider,
            "range": _range,
            "number": _number,
            "action": _action,
            "json": _json,
            "ref": _ref,
        }
    )
)


def to_component(control: Control, value: Value) -> object:
    """Return a value as its component holds it: a switch ``[True]`` or ``[]``, several values a list, a ``json`` value its text."""
    if control.kind == "switch":
        return [True] if value else []
    if control.kind in ("checklist", "multiselect", "range"):
        return list(value or [])
    if control.kind == "json":
        return json.dumps(value, sort_keys=True, separators=(",", ":"))
    return value


def from_component(control: Control, value: object) -> object:
    """Return a component's value as coercion takes it: a switch's ``[True]`` or ``[]`` as True or False."""
    if control.kind == "switch" and isinstance(value, list):
        return bool(value)
    return value


def box_style(shown: bool) -> dict:
    """Return the style of a control's box, shown or hidden."""
    return {"marginBottom": "12px"} if shown else {"display": "none"}


def control_box(
    control: Control,
    node: str,
    value: Value = None,
    *,
    shown: bool = True,
    components: Mapping[str, Callable] = COMPONENTS,
) -> html.Div:
    """Return a control with its label (a switch and an action are their own), at a value (None: its default).

    Parameters
    ----------
    control
        The control to draw.
    node
        The node whose value it sets (its id's ``node``).
    value
        The value to draw it at; None: its default.
    shown
        False: drawn hidden (its ``when`` does not hold).
    components
        The function that builds each control kind's component, by kind.
    """
    value = default(control) if value is None else value
    role = "action" if control.kind == "action" else "control"
    component = components[control.kind](
        control, cid(node, role, control.key), to_component(control, value)
    )
    label = (
        []
        if control.kind in ("switch", "action")
        else [html.Label(control.label, className="ck-label")]
    )
    style = box_style(shown)
    return html.Div(
        [*label, component],
        id=cid(node, "box", control.key),
        className="ck-control",
        style=style,
    )
