"""The example with app pages and a reference: the scenario's tiles on three pages (the level on each), compared with a baseline series group.

The baseline has no tiles: it is compared with, and its controls show in the sidebar
under the scenario's while it is. "Compare with" (the scenario's) chooses it or none. The third page, the board, is drawn
in the layout grid (extra ``grid``): "Edit layout" unlocks its tiles to be moved and
resized; the copied link keeps their places.

Run from this folder: ``uv run python pages.py`` (port from ``PORT``, default 8050).
"""

import os

from backend import BACKEND, SERIES

import dash_cockpit

# the series group with a reference: another series group to compare with (its id, or
# "" for none; the choices come from the state)
COMPARE = {"key": "compare", "label": "Compare with", "kind": "ref", "default": ""}
SCENARIO = {
    **BACKEND,
    "groups": {
        "series": {**BACKEND["groups"]["series"], "controls": [*SERIES, COMPARE]}
    },
}

START = {
    "v": 1,
    "nodes": [
        {
            "id": "walk-1",
            "backend": "walk",
            "group": "series",
            "title": "Scenario",
            "values": {"compare": "walk-5"},
        },
        {
            "id": "walk-2",
            "backend": "walk",
            "view": "line",
            "parent": "walk-1",
            "values": {},
        },
        {
            "id": "walk-3",
            "backend": "walk",
            "view": "growth",
            "parent": "walk-1",
            "values": {},
        },
        {
            "id": "walk-4",
            "backend": "walk",
            "view": "summary",
            "parent": "walk-1",
            "values": {},
        },
        # the baseline: no trend
        {
            "id": "walk-5",
            "backend": "walk",
            "group": "series",
            "title": "Baseline",
            "values": {"trend": 0.0},
        },
    ],
}
# the pages say where tiles go; the group says what they share: the level is on both
PAGES = [
    {
        "id": "overview",
        "label": "Overview",
        "template": ["level summary"],
        "place": {"walk-2": "level", "walk-4": "summary"},
    },
    {
        "id": "detail",
        "label": "Detail",
        "template": ["level level", "growth summary"],
        "place": {"walk-2": "level", "walk-3": "growth", "walk-4": "summary"},
    },
    # the template gives the board's first places; the viewer moves and resizes from there
    {
        "id": "board",
        "label": "Board",
        "template": ["level growth", "summary summary"],
        "place": {"walk-2": "level", "walk-3": "growth", "walk-4": "summary"},
    },
]

app = dash_cockpit.build(
    SCENARIO, title="Random walk: pages", start=START, pages=PAGES, grid=["board"]
)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
