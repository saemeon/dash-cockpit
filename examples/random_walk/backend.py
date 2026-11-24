"""A synthetic backend: a random walk, one group of shared controls and three views.

A click on the level sets the months of the series (every tile of the group follows);
the group's Reset button sets its defaults. With a reference (``pages.py`` adds a
"Compare with" control), the level draws it dashed and the summary lists its last level.

Plain mappings, the standard library and plotly only; it imports nothing of dash-cockpit.
"""

import itertools
import json
import random
import statistics

import plotly.graph_objects as go

# the group: shared by the tiles that sit in it
SERIES = [
    {
        "key": "seed",
        "label": "Seed",
        "kind": "number",
        "default": 1,
        "min": 0,
        "max": 999,
        "step": 1,
        "help": "The start of the random numbers: the same seed gives the same walk.",
    },
    {
        "key": "months",
        "label": "Months",
        "kind": "slider",
        "default": 60,
        "min": 12,
        "max": 240,
        "step": 12,
    },
    {
        "key": "trend",
        "label": "Trend per month (%)",
        "kind": "slider",
        "default": 0.2,
        "min": -1.0,
        "max": 1.0,
        "step": 0.1,
        "help": "The growth the level has each month on average, before the noise.",
    },
    {
        "key": "noise",
        "label": "Noise (%)",
        "kind": "slider",
        "default": 1.0,
        "min": 0.0,
        "max": 5.0,
        "step": 0.5,
        "help": "The standard deviation of the monthly growth around the trend.",
    },
    {"key": "reset", "label": "Reset", "kind": "action"},
]
LINE = [
    {
        "key": "log",
        "label": "Log scale",
        "kind": "switch",
        "default": False,
        "help": "On: equal steps on the axis are equal growth rates.",
    }
]
GROWTH = [
    {
        "key": "bins",
        "label": "Bins",
        "kind": "slider",
        "default": 20,
        "min": 5,
        "max": 60,
        "step": 5,
    }
]


def simulate(seed: int, months: int, trend: float, noise: float) -> list[float]:
    """Return a level per month: 100 compounded by the trend and Gaussian noise (both in percent)."""
    rng, level, out = random.Random(seed), 100.0, []
    for _ in range(months):
        level *= 1 + trend / 100 + rng.gauss(0, noise / 100)
        out.append(level)
    return out


def _series(values: dict) -> list[float]:
    return simulate(values["seed"], values["months"], values["trend"], values["noise"])


def _growth(levels: list[float]) -> list[float]:
    return [b / a - 1 for a, b in itertools.pairwise(levels)]


def line(values: dict, context: dict) -> list[dict]:
    """Draw the level over time."""
    y = _series(values)
    fig = go.Figure(
        go.Scatter(x=list(range(1, len(y) + 1)), y=y, mode="lines", name="This series")
    )
    # the reference: the same view settings (months, log scale), its own group values
    ref = context.get("reference")
    if ref:
        r = _series(ref["values"])
        fig.add_scatter(
            x=list(range(1, len(r) + 1)),
            y=r,
            mode="lines",
            name="Compared with",
            line={"dash": "dash"},
        )
    fig.update_layout(showlegend=bool(ref), legend={"orientation": "h", "y": 1.1})
    fig.update_yaxes(type="log" if values["log"] else "linear")
    fig.update_layout(margin={"l": 40, "r": 10, "t": 10, "b": 30})
    table = {
        "columns": ["month", "level"],
        "rows": [[i + 1, v] for i, v in enumerate(y)],
    }
    return [
        {
            "kind": "figure",
            "id": "line",
            "data": json.loads(fig.to_json()),
            "title": "Level",
            "table": table,
            "info": "One point per month. The level starts at 100.",
        }
    ]


def growth(values: dict, context: dict) -> list[dict]:
    """Draw the distribution of month-on-month growth."""
    g = _growth(_series(values))
    fig = go.Figure(go.Histogram(x=g, nbinsx=values["bins"]))
    fig.update_layout(margin={"l": 40, "r": 10, "t": 10, "b": 30})
    table = {
        "columns": ["month", "growth"],
        "rows": [[i + 2, v] for i, v in enumerate(g)],
    }
    figure = {
        "kind": "figure",
        "id": "growth",
        "data": json.loads(fig.to_json()),
        "title": "Month-on-month growth",
        "table": table,
        "info": "Each bar counts the months whose growth falls in its bin.",
    }
    return [figure]


def summary(values: dict, context: dict) -> list[dict]:
    """List the last level and the mean and spread of growth; show the tile's width, as the cockpit measured it."""
    y = _series(values)
    g = _growth(y)
    rows = [
        ["last level", y[-1]],
        ["mean growth", statistics.fmean(g)],
        ["sd of growth", statistics.stdev(g)],
    ]
    ref = context.get("reference")
    if ref:
        rows.append(["last level compared with", _series(ref["values"])[-1]])
    width = context.get("width_px")
    tile = f"Tile: span {context.get('span', 1)}, " + (
        f"about {width} px wide." if width else "width not measured."
    )
    return [
        {
            "kind": "table",
            "data": {"columns": ["measure", "value"], "rows": rows},
            "title": "Summary",
            "info": "Growth is the change of the level from one month to the next.",
        },
        {
            "kind": "text",
            "data": f"{values['months']} months, seed {values['seed']}.",
            "caption": tile,
        },
    ]


def line_event(values: dict, event: dict, context: dict) -> dict:
    """Handle a click on a point of the level: the series ends at that month (a whole year, at least one); the menu's "Show 20 years": 240 months."""
    if event["type"] == "menu" and event["source"] == "all":
        return {"months": 240}
    if event["type"] != "click":
        return {}
    points = (event.get("data") or {}).get("points") or []
    month = points[0].get("x") if points else None
    if not isinstance(month, int | float):
        return {}
    return {"months": max(12, round(month / 12) * 12)}


def series_event(values: dict, event: dict, context: dict) -> dict:
    """Handle the Reset button: set every setting of the series back to its default."""
    if event["type"] == "action" and event["source"] == "reset":
        return {c["key"]: c["default"] for c in SERIES if c["kind"] != "action"}
    return {}


BACKEND = {
    "id": "walk",
    "title": "Random walk",
    "description": "A synthetic random walk: a level compounded by a trend and Gaussian noise.",
    "version": 1,
    "groups": {
        "series": {"label": "Series", "controls": SERIES, "on_event": series_event}
    },
    "views": {
        "line": {
            "label": "Level",
            "run": line,
            "controls": LINE,
            "on_event": line_event,
            "description": "The level over time; a click on a point ends the series at that month.",
            "menu": [
                {"id": "all", "label": "Show 20 years"},
                {
                    "id": "plotly",
                    "label": "About plotly",
                    "href": "https://plotly.com/python/",
                },
            ],
        },
        "growth": {
            "label": "Growth",
            "run": growth,
            "controls": GROWTH,
            "description": "The distribution of the monthly growth of the level.",
        },
        "summary": {
            "label": "Summary",
            "run": summary,
            "description": "The last level and the mean and spread of the monthly growth.",
        },
    },
}
