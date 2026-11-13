"""The example cockpit: two pages, the random walk (a series group with three tiles) and the mix of three walks (drawn with the example's own element kinds).

Run from this folder: ``uv run python app.py`` (port from ``PORT``, default 8050).
"""

import os

from backend import BACKEND
from elements import ELEMENTS
from mix import BACKEND as MIX

import dash_cockpit

app = dash_cockpit.build([BACKEND, MIX], title="Random walk", elements=ELEMENTS)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
