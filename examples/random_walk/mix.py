"""A second backend: a mix of three random walks, weighted, with a slider and a lock per walk.

The weights and locks sit in the group, so every tile follows: the rows (a whole row
wide; the element ``rows``, with the locks also as ``chips``, drawn by ``elements.py``),
the mix over time, the shares. A weight set moves the free others, in their old
proportions, so the weights add up to 100; a locked weight stays. The walk set last is
a hidden control: held in the group and in links, shown only in the shares' caption.

Plain mappings, the standard library and plotly only; it imports nothing of dash-cockpit.
"""

import json

import plotly.graph_objects as go
from backend import simulate

WALKS = {"a": ("Walk A", 11), "b": ("Walk B", 12), "c": ("Walk C", 13)}
MONTHS = 120
WEIGHTS = [
    *({"key": f"w_{k}", "label": f"Weight of {label}", "kind": "slider", "default": d, "min": 0, "max": 100, "step": 1} for (k, (label, _)), d in zip(WALKS.items(), (50, 30, 20), strict=True)),
    {"key": "locked", "label": "Locked", "kind": "checklist", "options": [(k, label) for k, (label, _) in WALKS.items()]},
    {"key": "live", "label": "Rows follow while a slider moves", "kind": "switch", "default": False},
    # the walk whose weight was set last: written by the rows' events, never drawn
    {"key": "last", "label": "Set last", "kind": "select", "options": ["", *WALKS], "default": "", "hidden": True},
]


def _weights(values: dict) -> dict[str, int]:
    return {k: values[f"w_{k}"] for k in WALKS}


def _walks() -> dict[str, list[float]]:
    return {k: simulate(seed, MONTHS, 0.2, 1.0) for k, (_, seed) in WALKS.items()}


def _level(values: dict, walks: dict[str, list[float]]) -> list[float]:
    weights = _weights(values)
    return [sum(weights[k] / 100 * walks[k][t] for k in WALKS) for t in range(MONTHS)]


def _shares(values: dict, walks: dict[str, list[float]]) -> dict[str, float]:
    weights, last = _weights(values), _level(values, walks)[-1]
    return {k: weights[k] / 100 * walks[k][-1] / last if last else 0.0 for k in WALKS}


def rows(values: dict, context: dict) -> list[dict]:
    """A row per walk (its weight's slider, a lock, its last level, its share of the mix) and the locks as chips."""
    weights, locked, walks = _weights(values), set(values["locked"]), _walks()
    shares = _shares(values, walks)
    found = [
        {
            "id": k, "label": label, "sub": f"seed {seed}",
            "slider": {"value": weights[k], "min": 0, "max": 100, "step": 1},
            "cells": {"level": {"value": walks[k][-1], "display": f"{walks[k][-1]:.1f}"}, "share": {"value": shares[k], "display": f"{shares[k]:.0%}"}},
            "state": "locked" if k in locked else "free", "tip": f"weight {weights[k]}, last level {walks[k][-1]:.1f}",
        }
        for k, (label, seed) in WALKS.items()
    ]  # fmt: skip
    columns = [{"id": "weight", "label": "Weight"}, {"id": "level", "label": "Last level"}, {"id": "share", "label": "Share"}]
    table = {"columns": ["walk", "weight", "locked", "last level", "share"], "rows": [[k, weights[k], k in locked, walks[k][-1], shares[k]] for k in WALKS]}
    chips = [{"id": f"lock:{k}", "label": f"{WALKS[k][0]} = {weights[k]}", "tone": "warn", "removable": True, "tip": "locked"} for k in WALKS if k in locked]
    chips.append({"id": "total", "label": f"total {sum(weights.values())}", "tone": "neutral"})
    data = {"columns": columns, "rows": found, "updatemode": "drag" if values["live"] else "mouseup"}
    return [
        {"kind": "rows", "id": "walks", "data": data, "table": table},
        {"kind": "chips", "id": "locks", "data": {"items": chips}, "table": {"columns": ["chip"], "rows": [[c["label"]] for c in chips]}},
    ]


def level(values: dict, context: dict) -> list[dict]:
    """The mix over time."""
    y = _level(values, _walks())
    fig = go.Figure(go.Scatter(x=list(range(1, MONTHS + 1)), y=y, mode="lines"))
    fig.update_layout(margin={"l": 40, "r": 10, "t": 10, "b": 30})
    table = {"columns": ["month", "level"], "rows": [[i + 1, v] for i, v in enumerate(y)]}
    return [{"kind": "figure", "id": "mix", "data": json.loads(fig.to_json()), "title": "Mix", "table": table}]


def shares(values: dict, context: dict) -> list[dict]:
    """The weights and each walk's share of the mix's last level."""
    weights, found = _weights(values), _shares(values, _walks())
    table = {"columns": ["walk", "weight", "share"], "rows": [[WALKS[k][0], weights[k], round(found[k], 4)] for k in WALKS]}
    last = f"Set last: {WALKS[values['last']][0]}." if values["last"] else "No weight set yet."
    return [{"kind": "table", "data": table, "title": "Shares", "caption": last}]


def rebalance(weights: dict[str, int], locked: set[str], target: str, value: float) -> dict[str, int]:
    """Return the weights with one set: the free others share what the locked ones and it leave of 100, in their old proportions."""
    fixed = sum(w for k, w in weights.items() if k in locked and k != target)
    free = [k for k in weights if k not in locked and k != target]
    value = max(0, min(round(value), 100 - fixed)) if free else 100 - fixed
    rest, before = 100 - fixed - value, sum(weights[k] for k in free)
    found = {**weights, target: value}
    for k in free:
        found[k] = round(rest * weights[k] / before) if before else round(rest / len(free))
    if free:
        found[free[-1]] += 100 - sum(found.values())  # rounding: the last free one takes the rest
    return found


def rows_event(values: dict, event: dict, context: dict) -> dict:
    """A row's slider sets its weight (the free others follow); its lock, or a chip's remove, locks or frees it."""
    if event["type"] != "element":
        return {}
    data, locked = event["data"], list(values["locked"])
    target, action = data["target"].removeprefix("lock:"), data["action"]
    if target not in WALKS:
        return {}
    if action == "set" and target not in locked and isinstance(data["value"], int | float):
        return {**{f"w_{k}": w for k, w in rebalance(_weights(values), set(locked), target, data["value"]).items()}, "last": target}
    if action == "lock" and target not in locked:
        return {"locked": [*locked, target]}
    if action in ("unlock", "remove"):
        return {"locked": [k for k in locked if k != target]}
    return {}


BACKEND = {
    "id": "mix",
    "title": "Mix",
    "version": 1,
    "groups": {"weights": {"label": "Weights", "controls": WEIGHTS}},
    "views": {
        "rows": {"label": "Walks", "run": rows, "on_event": rows_event, "span": "full"},
        "level": {"label": "Mix", "run": level, "span": 2},
        "shares": {"label": "Shares", "run": shares},
    },
}
