"""The id of every component the shell matches by pattern: four keys, one shape; a part of an element (``part``) four more."""

import json

from dash import ALL

#: The ``type`` of every cockpit id.
TYPE = "ck"
#: The roles: a tile's frame ``tile``, its ``resolved`` store and ``body``; a ``control``, its ``box`` (label
#: and component) and an ``action`` button (key: the control's key); a figure's
#: component ``el`` and any other element's ``item`` (key: the element id); a ``menu``
#: item (key: ``settings``, ``refresh``, ``download``, ``about``); a tile's auto-refresh
#: ``interval``; an item of a view's own menu ``custom`` (key: its id); an "Own" switch ``own`` (key: the inherited
#: control's key); a collapsible ``section`` of controls and the ``sections`` holding
#: them (key: the section's name, prefixed ``from:`` for inherited controls). A part of
#: an element that emits events has the role ``el`` and four more keys (``part``). A
#: group's choice of layout template: ``layout``. A tile's last answer with the hash of the
#: values it ran for: ``result``.
ROLES = (
    "tile",
    "resolved",
    "body",
    "result",
    "control",
    "box",
    "action",
    "el",
    "item",
    "menu",
    "custom",
    "interval",
    "own",
    "section",
    "sections",
    "layout",
)


def cid(node: str, role: str, key: str = "") -> dict:
    """Return the id of a node's component."""
    return {"type": TYPE, "node": node, "role": role, "key": key}


def pattern(role: str, *, node: object = ALL, key: object = ALL) -> dict:
    """Return an id pattern for callbacks (``ALL`` or ``MATCH`` in place of a node or key)."""
    return {"type": TYPE, "node": node, "role": role, "key": key}


#: How a part of an element emits: ``click`` (its ``n_clicks``), ``release`` (its
#: ``value``, set when the user lets go), ``drag`` (a slider: its ``drag_value`` while
#: it moves, its ``value`` on release).
ON = ("click", "release", "drag")


#: The longest ``drawn`` of a part's id (the value it is drawn with, as JSON), in
#: characters: the id travels with every request of the events callback.
MAX_DRAWN = 200


def part(
    element_id: dict,
    target: str,
    action: str,
    *,
    on: str = "click",
    drawn: object = None,
) -> dict:
    """Return the id of a part of an element that emits events: the element's node and key, role ``el``, and the part's ``target``, ``action``, ``on`` and ``drawn``.

    Parameters
    ----------
    element_id
        The id the element's renderer was given.
    target
        The sub-item the part acts on (a row, a chip, a needle).
    action
        The verb its event carries (``set``, ``lock``, ``remove``, ...).
    on
        One of ``ON``: what the part emits on.
    drawn
        The value the part is drawn with (``release``, ``drag``), JSON-plain: a value
        equal to it is a redraw, not a change, and emits nothing. A number, a short
        string or a short list: written as JSON, at most ``MAX_DRAWN`` characters.

    Raises
    ------
    ValueError
        If ``on`` is not one of ``ON``, or ``drawn`` is longer than ``MAX_DRAWN``.
    """
    if on not in ON:
        raise ValueError(f"on is one of {list(ON)}, not {on!r}")
    written = json.dumps(drawn, sort_keys=True)
    if len(written) > MAX_DRAWN:
        raise ValueError(
            f"drawn is at most {MAX_DRAWN} characters as JSON, not {len(written)}:"
            " a part holds one value, not the element's data"
        )
    return {
        "type": TYPE, "node": element_id["node"], "role": "el", "key": element_id["key"],
        "target": str(target), "action": str(action), "on": on, "drawn": written,
    }  # fmt: skip


def part_pattern(on: str) -> dict:
    """Return the pattern of the parts that emit on ``on`` (one of ``ON``), for callbacks."""
    return {
        "type": TYPE,
        "node": ALL,
        "role": "el",
        "key": ALL,
        "target": ALL,
        "action": ALL,
        "on": on,
        "drawn": ALL,
    }


def redrawn(id_: dict, value: object) -> bool:
    """Return whether a part's value is the one it was drawn with (a number equal to it counts); never for an id whose ``drawn`` is longer than ``MAX_DRAWN`` (``part`` makes none)."""
    written = id_.get("drawn", "null")
    if not isinstance(written, str) or len(written) > MAX_DRAWN:
        return False
    try:
        drawn = json.loads(written)
    except (TypeError, ValueError):
        return False
    numbers = all(
        isinstance(v, int | float) and not isinstance(v, bool) for v in (drawn, value)
    )
    return (
        drawn == value
        if numbers
        else json.dumps(drawn, sort_keys=True) == json.dumps(value, sort_keys=True)
    )
