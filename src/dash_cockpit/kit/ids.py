"""The id of every component the shell matches by pattern: four keys, one shape."""

from dash import ALL

#: The ``type`` of every cockpit id.
TYPE = "ck"
#: The roles: a tile's ``resolved`` store and ``body``; a ``control`` and an ``action``
#: button (key: the control's key); an element's component ``el`` (key: the element id);
#: a ``menu`` item (key: ``settings``, ``download``); an "Own" switch ``own`` (key: the
#: inherited control's key).
ROLES = ("resolved", "body", "control", "action", "el", "menu", "own")


def cid(node: str, role: str, key: str = "") -> dict:
    """Return the id of a node's component."""
    return {"type": TYPE, "node": node, "role": role, "key": key}


def pattern(role: str, *, node: object = ALL, key: object = ALL) -> dict:
    """Return an id pattern for callbacks (``ALL`` or ``MATCH`` in place of a node or key)."""
    return {"type": TYPE, "node": node, "role": role, "key": key}
