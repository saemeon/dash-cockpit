"""A second backend: a mix of three random walks, weighted, with a slider and a lock per walk.

The weights and locks sit in the group, so every tile follows: the headline (frameless;
three figures side by side, a ``columns`` element), the rows (a whole row wide; the
element ``rows``, with the locks also as ``chips``, drawn by ``elements.py``), the mix
over time, the shares. The group's shared step (``prepare``) simulates the walks and the
mix once per change of the weights; every tile reads it from ``context["shared"]``. The
page is laid out by a template (``layouts``: a dashboard, or the tiles stacked). A
weight set moves the free others, in their old proportions, so the weights add up to
100; a locked weight stays. The locks are one hidden ``json`` control (walk -> the
weight it was locked at), the walk set last a hidden ``select``: both held in the group
and in links, never drawn.

Plain mappings, the standard library and plotly only; it imports nothing of dash-cockpit.
"""

import json
import logging

import plotly.graph_objects as go
from backend import simulate

logger = logging.getLogger("random_walk.mix")

WALKS = {"a": ("Walk A", 11), "b": ("Walk B", 12), "c": ("Walk C", 13)}
MONTHS = 120


def _valid_locks(value: object) -> str | None:
    """Return why a value is no set of locks (walk -> a weight from 0 to 100), or None."""
    if not isinstance(value, dict):
        return "locks are an object"
    if any(
        k not in WALKS
        or isinstance(w, bool)
        or not isinstance(w, int | float)
        or not 0 <= w <= 100
        for k, w in value.items()
    ):
        return "locks are walks with a weight from 0 to 100"
    return None


WEIGHTS = [
    *(
        {
            "key": f"w_{k}",
            "label": f"Weight of {label}",
            "kind": "slider",
            "default": d,
            "min": 0,
            "max": 100,
            "step": 1,
        }
        for (k, (label, _)), d in zip(WALKS.items(), (50, 30, 20), strict=True)
    ),
    {
        "key": "live",
        "label": "Rows follow while a slider moves",
        "kind": "switch",
        "default": False,
    },
    # the locked walks with the weight each was locked at: written by the rows' events, never drawn
    {
        "key": "locks",
        "label": "Locks",
        "kind": "json",
        "default": {},
        "hidden": True,
        "validate": _valid_locks,
    },
    # the walk whose weight was set last: written by the rows' events, never drawn
    {
        "key": "last",
        "label": "Set last",
        "kind": "select",
        "options": ["", *WALKS],
        "default": "",
        "hidden": True,
    },
]
# a dashboard (the headline across, the rows across, the mix two thirds wide) or the tiles stacked
LAYOUTS = {
    "dashboard": ["headline headline headline", "rows rows rows", "level level shares"],
    "stacked": ["headline", "level", "shares", "rows"],
}


def _weights(values: dict) -> dict[str, int]:
    return {k: values[f"w_{k}"] for k in WALKS}


def prepare(values: dict, context: dict) -> dict:
    """Run the group's shared step: compute each walk, the mix over time and each walk's share of its last level."""
    logger.info("mix: prepared for %s", context.get("node"))
    weights = _weights(values)
    walks = {k: simulate(seed, MONTHS, 0.2, 1.0) for k, (_, seed) in WALKS.items()}
    level = [sum(weights[k] / 100 * walks[k][t] for k in WALKS) for t in range(MONTHS)]
    last = level[-1]
    shares = {k: weights[k] / 100 * walks[k][-1] / last if last else 0.0 for k in WALKS}
    return {"walks": walks, "level": level, "shares": shares}


def headline(values: dict, context: dict) -> list[dict]:
    """Show the mix's last level, its change over the last year and the largest share, side by side."""
    shared = context["shared"]
    level, shares = shared["level"], shared["shares"]
    change = level[-1] / level[-13] - 1
    top = max(shares, key=shares.get)
    figures = [
        {"kind": "text", "data": f"{level[-1]:.1f}", "title": "Mix, last month"},
        {"kind": "text", "data": f"{change:+.1%}", "title": "Over a year"},
        {
            "kind": "text",
            "data": f"{WALKS[top][0]}, {shares[top]:.0%}",
            "title": "Largest share",
        },
    ]
    table = {
        "columns": ["measure", "value"],
        "rows": [
            ["last level", level[-1]],
            ["change over a year", change],
            ["largest share", WALKS[top][0]],
        ],
    }
    return [
        {
            "kind": "columns",
            "id": "headline",
            "data": [[f] for f in figures],
            "widths": [1, 1, 1],
            "table": table,
        }
    ]


def rows(values: dict, context: dict) -> list[dict]:
    """List a row per walk (its weight's slider, a lock, its last level, its share of the mix) and the locks as chips."""
    weights, locks, shared = _weights(values), values["locks"], context["shared"]
    walks, shares = shared["walks"], shared["shares"]
    found = [
        {
            "id": k, "label": label, "sub": f"seed {seed}",
            "slider": {"value": weights[k], "min": 0, "max": 100, "step": 1},
            "cells": {"level": {"value": walks[k][-1], "display": f"{walks[k][-1]:.1f}"}, "share": {"value": shares[k], "display": f"{shares[k]:.0%}"}},
            "state": "locked" if k in locks else "free", "tip": f"weight {weights[k]}, last level {walks[k][-1]:.1f}",
        }
        for k, (label, seed) in WALKS.items()
    ]  # fmt: skip
    columns = [
        {"id": "weight", "label": "Weight"},
        {"id": "level", "label": "Last level"},
        {"id": "share", "label": "Share"},
    ]
    table = {
        "columns": ["walk", "weight", "locked", "last level", "share"],
        "rows": [[k, weights[k], k in locks, walks[k][-1], shares[k]] for k in WALKS],
    }
    chips = [
        {
            "id": f"lock:{k}",
            "label": f"{WALKS[k][0]} locked at {locks[k]:g}",
            "tone": "warn",
            "removable": True,
            "tip": "locked",
        }
        for k in WALKS
        if k in locks
    ]
    chips.append(
        {"id": "total", "label": f"total {sum(weights.values())}", "tone": "neutral"}
    )
    data = {
        "columns": columns,
        "rows": found,
        "updatemode": "drag" if values["live"] else "mouseup",
    }
    return [
        {"kind": "rows", "id": "walks", "data": data, "table": table},
        {
            "kind": "chips",
            "id": "locks",
            "data": {"items": chips},
            "table": {"columns": ["chip"], "rows": [[c["label"]] for c in chips]},
        },
    ]


def level(values: dict, context: dict) -> list[dict]:
    """Draw the mix over time."""
    y = context["shared"]["level"]
    fig = go.Figure(go.Scatter(x=list(range(1, MONTHS + 1)), y=y, mode="lines"))
    fig.update_layout(margin={"l": 40, "r": 10, "t": 10, "b": 30})
    table = {
        "columns": ["month", "level"],
        "rows": [[i + 1, v] for i, v in enumerate(y)],
    }
    return [
        {
            "kind": "figure",
            "id": "mix",
            "data": json.loads(fig.to_json()),
            "title": "Mix",
            "table": table,
        }
    ]


def shares(values: dict, context: dict) -> list[dict]:
    """List the weights and each walk's share of the mix's last level."""
    weights, found = _weights(values), context["shared"]["shares"]
    table = {
        "columns": ["walk", "weight", "share"],
        "rows": [[WALKS[k][0], weights[k], round(found[k], 4)] for k in WALKS],
    }
    last = (
        f"Set last: {WALKS[values['last']][0]}."
        if values["last"]
        else "No weight set yet."
    )
    return [{"kind": "table", "data": table, "title": "Shares", "caption": last}]


def rebalance(
    weights: dict[str, int], locked: set[str], target: str, value: float
) -> dict[str, int]:
    """Return the weights with one set: the free others share what the locked ones and it leave of 100, in their old proportions."""
    fixed = sum(w for k, w in weights.items() if k in locked and k != target)
    free = [k for k in weights if k not in locked and k != target]
    value = max(0, min(round(value), 100 - fixed)) if free else 100 - fixed
    rest, before = 100 - fixed - value, sum(weights[k] for k in free)
    found = {**weights, target: value}
    for k in free:
        found[k] = (
            round(rest * weights[k] / before) if before else round(rest / len(free))
        )
    if free:
        found[free[-1]] += 100 - sum(
            found.values()
        )  # rounding: the last free one takes the rest
    return found


def rows_event(values: dict, event: dict, context: dict) -> dict:
    """Handle the rows: a row's slider sets its weight (the free others follow); its lock locks it at its weight, the lock again or a chip's remove frees it."""
    if event["type"] != "element":
        return {}
    data, locks = event["data"], dict(values["locks"])
    target, action = data["target"].removeprefix("lock:"), data["action"]
    if target not in WALKS:
        return {}
    if (
        action == "set"
        and target not in locks
        and isinstance(data["value"], int | float)
    ):
        return {
            **{
                f"w_{k}": w
                for k, w in rebalance(
                    _weights(values), set(locks), target, data["value"]
                ).items()
            },
            "last": target,
        }
    if action == "lock" and target not in locks:
        return {"locks": {**locks, target: values[f"w_{target}"]}}
    if action in ("unlock", "remove") and target in locks:
        return {"locks": {k: w for k, w in locks.items() if k != target}}
    return {}


BACKEND = {
    "id": "mix",
    "title": "Mix",
    "version": 1,
    # prepare reads the weights only: a lock or the live switch prepares nothing
    "groups": {
        "weights": {
            "label": "Weights",
            "controls": WEIGHTS,
            "prepare": prepare,
            "reads": [f"w_{k}" for k in WALKS],
            "layouts": LAYOUTS,
        }
    },
    "views": {
        "headline": {"label": "Headline", "run": headline, "chrome": False},
        "rows": {"label": "Walks", "run": rows, "on_event": rows_event, "span": "full"},
        "level": {"label": "Mix", "run": level, "span": 2},
        "shares": {"label": "Shares", "run": shares},
    },
}
