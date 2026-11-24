"""The example with two series: a second group nested in the first overrides only the seed.

Run from this folder: ``uv run python two_series.py`` (port from ``PORT``, default 8050).
"""

import os

from backend import BACKEND

import dash_cockpit

START = {
    "v": 1,
    "nodes": [
        {
            "id": "walk-1",
            "backend": "walk",
            "group": "series",
            "title": "Seed 1",
            "values": {},
        },
        {
            "id": "walk-2",
            "backend": "walk",
            "view": "line",
            "parent": "walk-1",
            "values": {},
        },
        {
            "id": "walk-6",
            "backend": "walk",
            "view": "summary",
            "parent": "walk-1",
            "values": {},
        },
        {
            "id": "walk-3",
            "backend": "walk",
            "group": "series",
            "parent": "walk-1",
            "title": "Seed 2",
            "values": {"seed": 2},
        },
        {
            "id": "walk-4",
            "backend": "walk",
            "view": "line",
            "parent": "walk-3",
            "values": {},
        },
        {
            "id": "walk-7",
            "backend": "walk",
            "view": "growth",
            "parent": "walk-3",
            "values": {"bins": 30},
        },
        {
            "id": "walk-5",
            "backend": "walk",
            "view": "summary",
            "title": "On its own (defaults)",
            "values": {},
        },
    ],
}

# the "Report" button, with the extra "report" (dash-reportbuilder)
try:
    from dash_cockpit import report

    REPORT = report.plugin()
except ImportError:
    REPORT = None

app = dash_cockpit.build(
    BACKEND, title="Random walk: two series", start=START, report=REPORT
)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
