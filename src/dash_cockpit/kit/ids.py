"""The id of every component the shell matches by pattern: four keys, one shape."""

from dash import ALL

#: The ``type`` of every cockpit id.
TYPE = "ck"
#: The roles: a tile's ``resolved`` store and ``body``; a ``control``, its ``box`` (label
#: and component) and an ``action`` button (key: the control's key); a figure's
#: component ``el`` and any other element's ``item`` (key: the element id); a ``menu``
#: item (key: ``settings``, ``download``); an "Own" switch ``own`` (key: the inherited
#: control's key); a collapsible ``section`` of controls and the ``sections`` holding
#: them (key: the section's name, prefixed ``from:`` for inherited controls).
ROLES = ("resolved", "body", "control", "box", "action", "el", "item", "menu", "own", "section", "sections")


def cid(node: str, role: str, key: str = "") -> dict:
    """Return the id of a node's component."""
    return {"type": TYPE, "node": node, "role": role, "key": key}


def pattern(role: str, *, node: object = ALL, key: object = ALL) -> dict:
    """Return an id pattern for callbacks (``ALL`` or ``MATCH`` in place of a node or key)."""
    return {"type": TYPE, "node": node, "role": role, "key": key}
