"""The example cockpit: two pages, the random walk (a series group with three tiles) and the mix of three walks (drawn with the example's own element kinds).

Run from this folder: ``uv run python app.py`` (port from ``PORT``, default 8050).
"""

import logging
import os

from backend import BACKEND
from elements import ELEMENTS
from mix import BACKEND as MIX

import dash_cockpit

# the mix's shared step logs each run: one per change of the weights
logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(name)s %(message)s")
logging.getLogger("random_walk").setLevel(logging.INFO)

app = dash_cockpit.build([BACKEND, MIX], title="Random walk", elements=ELEMENTS)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
