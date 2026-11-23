"""Parts of a project's element that emit events: a button and a slider on the ids of ``kit.ids.part``.

A renderer may build its own parts with any Dash component: a clickable one on
``part(id, target, action)`` with ``n_clicks``, one holding a value on ``part(id,
target, action, on="release", drawn=value)`` with ``value``.
"""

from dash import dcc, html

from dash_cockpit.kit.ids import part

#: How a slider sends its value: when released (``mouseup``) or while it moves (``drag``).
UPDATEMODES = ("mouseup", "drag")


def button(
    element_id: dict, target: str, action: str, children: object = None, **props: object
) -> html.Button:
    """Return a button that emits ``{"target": target, "action": action}`` when clicked."""
    return html.Button(
        children,
        id=part(element_id, target, action),
        n_clicks=0,
        type="button",
        **props,
    )


def slider(
    element_id: dict, target: str, value: float, min: float, max: float, step: float | None = None, *,
    action: str = "set", updatemode: str = "mouseup", **props: object,
) -> dcc.Slider:  # fmt: skip
    """Return a slider that emits ``{"target": target, "action": action, "value": <value>}``.

    Parameters
    ----------
    element_id
        The id the element's renderer was given.
    target
        The sub-item the slider acts on (a row, a needle).
    value
        The value the slider is drawn at.
    min
        The lowest value.
    max
        The highest value.
    step
        The step between values, as ``dcc.Slider`` takes it.
    action
        The verb its events carry.
    updatemode
        One of ``UPDATEMODES``: ``mouseup``, an event when the handle is released;
        ``drag``, events while it moves and one on release. While it is held, its tile
        is not redrawn.
    **props
        Further properties of the ``dcc.Slider``.
    """
    if updatemode not in UPDATEMODES:
        raise ValueError(
            f"updatemode is one of {list(UPDATEMODES)}, not {updatemode!r}"
        )
    on = "drag" if updatemode == "drag" else "release"
    # the value is sent on release; a drag part's moves come from its drag_value
    return dcc.Slider(
        min,
        max,
        step,
        value=value,
        id=part(element_id, target, action, on=on, drawn=value),
        updatemode="mouseup",
        **props,
    )
