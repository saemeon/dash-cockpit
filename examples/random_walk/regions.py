"""The example of regions: three series groups placed by the app, one per region, on every page.

The scenario's controls lie in a band above the tiles ("top"), the stress case's in the
bottom panel ("bottom", which the header's middle layout icon opens and shuts), and the
baseline's in the aside on the right ("right", above the docked settings; its "»" folds
it to a rail). Each page has an icon for the sidebar's rail. The bottom panel starts
shut (``collapsed``).

Run from this folder: ``uv run python regions.py`` (port from ``PORT``, default 8050).
"""

import os

from backend import BACKEND

import dash_cockpit


def _series(n: int, title: str, values: dict) -> list[dict]:
    """Return a series group node and its two tiles, the line and the summary."""
    group = f"walk-{n}"
    return [
        {"id": group, "backend": "walk", "group": "series", "title": title, "values": values},
        {"id": f"walk-{n + 1}", "backend": "walk", "view": "line", "parent": group, "values": {}},
        {"id": f"walk-{n + 2}", "backend": "walk", "view": "summary", "parent": group, "values": {}},
    ]  # fmt: skip


START = {
    "v": 1,
    "nodes": [
        *_series(1, "Scenario", {}),
        *_series(4, "Stress", {"noise": 3.0}),
        *_series(7, "Baseline", {"trend": 0.0}),
    ],
}
PAGES = [
    {
        "id": "scenario",
        "label": "Scenario",
        "icon": "📈",
        "template": ["level summary"],
        "place": {"walk-2": "level", "walk-3": "summary"},
    },
    {
        "id": "compare",
        "label": "Compare",
        "icon": "⚖",
        "template": ["scenario stress baseline"],
        "place": {"walk-2": "scenario", "walk-5": "stress", "walk-8": "baseline"},
    },
    {
        "id": "stress",
        "label": "Stress",
        "icon": "⚡",
        "template": ["level summary"],
        "place": {"walk-5": "level", "walk-6": "summary"},
    },
]

app = dash_cockpit.build(
    BACKEND,
    title="Random walk: regions",
    start=START,
    pages=PAGES,
    page_links="sidebar",
    regions={"walk-1": "top", "walk-4": "bottom", "walk-7": "right"},
    collapsed=["bottom"],
)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
