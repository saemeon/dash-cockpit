"""The example cockpit: two pages, the random walk (a series group with three tiles) and the mix of three walks (drawn with the example's own element kinds), and named presets.

Run from this folder: ``uv run python app.py`` (port from ``PORT``, default 8050). The
presets are files in ``presets/`` here (or the folder ``PRESETS`` names); one shipped
preset is read-only.
"""

import logging
import os
from pathlib import Path

from backend import BACKEND
from elements import ELEMENTS
from mix import BACKEND as MIX

import dash_cockpit
from dash_cockpit import presets
from dash_cockpit.core.saved import write_preset
from dash_cockpit.core.state import start_state

# the mix's shared step logs each run: one per change of the weights
logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(name)s %(message)s")
logging.getLogger("random_walk").setLevel(logging.INFO)

# a shipped preset: the default state with a longer walk of another seed, pinned
BACKENDS = {b.id: b for b in map(dash_cockpit.as_backend, [BACKEND, MIX])}
LONG = start_state(BACKENDS)
LONG["nodes"][0]["values"] = {"seed": 7, "months": 240}
SHIPPED = write_preset(LONG, BACKENDS, group="global", name="Seed 7, 20 years")
STORE = presets.FileStore(
    os.environ.get("PRESETS") or Path(__file__).parent / "presets", seed=[SHIPPED]
)

# the "Report" button, with the extra "report" (dash-reportbuilder)
try:
    from dash_cockpit import report

    REPORT = report.plugin()
except ImportError:
    REPORT = None

app = dash_cockpit.build(
    [BACKEND, MIX],
    title="Random walk",
    elements=ELEMENTS,
    report=REPORT,
    presets=presets.plugin(STORE),
)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
