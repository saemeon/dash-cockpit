"""What the callbacks share: the triggered pattern inputs of a role, and the log of write-back notes."""

import json
import logging

from dash import ctx

logger = logging.getLogger("dash_cockpit")


def triggered(kind: str) -> list[tuple[dict, object]]:
    """Return ``(id, value)`` of each triggered pattern input of a role, read from the inputs."""
    ids = [
        i
        for i in ctx.triggered_prop_ids.values()
        if isinstance(i, dict) and i.get("role") == kind
    ]
    values = {
        json.dumps(item["id"], sort_keys=True): item.get("value")
        for group in ctx.inputs_list
        for item in (group if isinstance(group, list) else [group])
    }
    return [(i, values.get(json.dumps(dict(i), sort_keys=True))) for i in ids]


def drawn(kind: str) -> list[tuple[dict, object]]:
    """Return ``(id, value)`` of every pattern input of a role, triggered or not, in the order drawn."""
    return [
        (item["id"], item.get("value"))
        for group in ctx.inputs_list
        for item in (group if isinstance(group, list) else [group])
        if isinstance(item.get("id"), dict) and item["id"].get("role") == kind
    ]


def log(notes: list[str]) -> None:
    """Log the notes of a write-back (``core.state.handle_event``)."""
    for note in notes:
        logger.warning("write-back: %s", note)
