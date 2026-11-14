"""The example with app pages: one series group, its tiles placed on two pages; the level shows on both.

Run from this folder: ``uv run python pages.py`` (port from ``PORT``, default 8050).
"""

import os

from backend import BACKEND

import dash_cockpit

START = {
    "v": 1,
    "nodes": [
        {"id": "walk-1", "backend": "walk", "group": "series", "title": "Scenario", "values": {}},
        {"id": "walk-2", "backend": "walk", "view": "line", "parent": "walk-1", "values": {}},
        {"id": "walk-3", "backend": "walk", "view": "growth", "parent": "walk-1", "values": {}},
        {"id": "walk-4", "backend": "walk", "view": "summary", "parent": "walk-1", "values": {}},
    ],
}
# the pages say where tiles go; the group says what they share: the level is on both
PAGES = [
    {"id": "overview", "label": "Overview", "template": ["level summary"], "place": {"walk-2": "level", "walk-4": "summary"}},
    {"id": "detail", "label": "Detail", "template": ["level level", "growth summary"], "place": {"walk-2": "level", "walk-3": "growth", "walk-4": "summary"}},
]

app = dash_cockpit.build(BACKEND, title="Random walk: pages", start=START, pages=PAGES)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
