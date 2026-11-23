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


def log(notes: list[str]) -> None:
    """Log the notes of a write-back (``core.state.handle_event``)."""
    for note in notes:
        logger.warning("write-back: %s", note)
