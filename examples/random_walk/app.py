"""The example cockpit: one random-walk series group with three tiles.

Run from this folder: ``uv run python app.py`` (port from ``PORT``, default 8050).
"""

import os

from backend import BACKEND

import dash_cockpit

app = dash_cockpit.build(BACKEND, title="Random walk")

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
