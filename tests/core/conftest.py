"""A small backend of plain functions (no plotly) and the state of the blueprint's §10.3."""

import copy

import pytest

from dash_cockpit.core.backend import as_backend

SERIES = [
    {
        "key": "seed",
        "label": "Seed",
        "kind": "number",
        "default": 1,
        "min": 0,
        "max": 999,
        "step": 1,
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
        "label": "Trend",
        "kind": "slider",
        "default": 0.2,
        "min": -1.0,
        "max": 1.0,
        "step": 0.1,
    },
    {
        "key": "noise",
        "label": "Noise",
        "kind": "slider",
        "default": 1.0,
        "min": 0.0,
        "max": 5.0,
        "step": 0.5,
    },
]


def _echo(values, context):
    return [{"kind": "text", "data": repr(sorted(values.items()))}]


def _fail(values, context):
    raise RuntimeError("secret detail")


WALK = as_backend(
    {
        "id": "walk",
        "title": "Random walk",
        "version": 1,
        "groups": {"series": {"label": "Series", "controls": SERIES}},
        "views": {
            "line": {
                "label": "Level",
                "run": _echo,
                "controls": [{"key": "log", "label": "Log", "kind": "switch"}],
            },
            "growth": {
                "label": "Growth",
                "run": _echo,
                "controls": [
                    {
                        "key": "bins",
                        "label": "Bins",
                        "kind": "slider",
                        "default": 20,
                        "min": 5,
                        "max": 60,
                        "step": 5,
                    }
                ],
            },
            "summary": {"label": "Summary", "run": _echo},
            "broken": {"label": "Broken", "run": _fail},
        },
    }
)
OTHER = as_backend(
    {
        "id": "other",
        "title": "Other",
        "groups": {
            "g": {
                "label": "G",
                "controls": [{"key": "seed", "label": "S", "kind": "number"}],
            }
        },
        "views": {"v": {"label": "V", "run": _echo}},
    }
)
BACKENDS = {"walk": WALK, "other": OTHER}

# the blueprint's §10.3, pinned
STATE = {
    "v": 1,
    "nodes": [
        {
            "id": "walk-1",
            "backend": "walk",
            "group": "series",
            "title": "Seed 1",
            "v": 1,
            "values": {"seed": 1, "months": 60, "trend": 0.2, "noise": 1.0},
        },
        {
            "id": "walk-2",
            "backend": "walk",
            "view": "line",
            "parent": "walk-1",
            "v": 1,
            "values": {"log": False},
        },
        {
            "id": "walk-3",
            "backend": "walk",
            "group": "series",
            "parent": "walk-1",
            "title": "Seed 2",
            "v": 1,
            "values": {"seed": 2},
        },
        {
            "id": "walk-4",
            "backend": "walk",
            "view": "growth",
            "parent": "walk-3",
            "v": 1,
            "values": {"bins": 30},
        },
        {"id": "walk-5", "backend": "walk", "view": "summary", "v": 1, "values": {}},
    ],
}


@pytest.fixture
def backends():
    return BACKENDS


@pytest.fixture
def state():
    return copy.deepcopy(STATE)
