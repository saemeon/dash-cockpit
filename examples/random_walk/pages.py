"""The example with app pages and a reference: the scenario's tiles on three pages (the level on each), compared with a baseline series group.

The baseline is compared with, and its controls show in the sidebar under the
scenario's while it is. "Compare with" (the scenario's) chooses it or none. The third
page, the board, is drawn in the layout grid (extra ``grid``): "Edit layout" unlocks its
tiles to be moved and resized; the copied link keeps their places. The fourth page
shows the baseline's own level.

The sidebar layout: the page links sit in the sidebar, above the controls; the
scenario's controls show there on every page, the baseline page too, which places none
of its tiles. A tile's settings open on its gear; docked (the header's choice), they
collapse to a rail on the right.

Ctrl+K or Cmd+K (or "Commands" in the header) opens the command palette: go to a
page, open a tile's settings, load a preset, or run one of the header's actions.

Run from this folder: ``uv run python pages.py`` (port from ``PORT``, default 8050).
"""

import os

from backend import BACKEND, SERIES

import dash_cockpit
from dash_cockpit import core, grid, palette, presets

# the series group with a reference: another series group to compare with (its id, or
# "" for none; the choices come from the state)
COMPARE = {
    "key": "compare",
    "label": "Compare with",
    "kind": "ref",
    "default": "",
    "section": "Compare",
}


def context(values: dict, context: dict) -> list[dict]:
    """Say what the pages show: one line of text, the same for every value."""
    return [
        {
            "kind": "text",
            "data": "A random walk on four pages: overview, detail, board and baseline.",
        }
    ]


# a line of context above the overview: no frame, no controls, and no key to own, so
# it has no settings (the palette lists none); its long description scrolls in the (i)
CONTEXT = {
    "label": "Context",
    "run": context,
    "chrome": False,
    "ownable": [],
    "description": (
        "The scenario is a synthetic random walk. Each month, the level grows by the "
        "trend and by Gaussian noise with the volatility you choose; the seed fixes "
        "the noise, so the same settings give the same series.\n\n"
        "The overview shows the level and a summary of the growth. The detail page "
        "adds the distribution of the monthly growth. The board shows the same tiles "
        "in a layout grid that you can edit: unlock it, then move and resize the "
        "tiles; the copied link keeps their places.\n\n"
        "The baseline is a second series group without a trend. The scenario is "
        'compared with it while "Compare with" names it: the summary then shows '
        "the last level of both, and the baseline's controls show in the sidebar "
        "under the scenario's.\n\n"
        "Every tile's settings open on its gear, in a drawer or docked on the right. "
        "Ctrl+K or Cmd+K opens the command palette."
    ),
}
SCENARIO = {
    **BACKEND,
    "groups": {
        # the "Compare" section starts folded (folded=): open it to choose a baseline
        "series": {
            **BACKEND["groups"]["series"],
            "controls": [*SERIES, COMPARE],
            "folded": ["Compare"],
        }
    },
    "views": {**BACKEND["views"], "context": CONTEXT},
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
        {
            "id": "walk-6",
            "backend": "walk",
            "view": "line",
            "parent": "walk-5",
            "values": {},
        },
        {
            "id": "walk-7",
            "backend": "walk",
            "view": "context",
            "parent": "walk-1",
            "values": {},
        },
    ],
}
# the pages say where tiles go; the group says what they share: the level is on both
PAGES = [
    {
        "id": "overview",
        "label": "Overview",
        "template": ["context context", "level summary"],
        "place": {"walk-7": "context", "walk-2": "level", "walk-4": "summary"},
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
    {
        "id": "baseline",
        "label": "Baseline",
        "template": ["level"],
        "place": {"walk-6": "level"},
    },
]

# a shipped preset that lands on the detail page, scrolled to the growth tile
SHIPPED = [
    core.write_preset(
        {
            **START,
            "nodes": [
                {**n, "values": {**n["values"], "seed": 4}}
                if n["id"] == "walk-1"
                else n
                for n in START["nodes"]
            ],
        },
        {"walk": core.as_backend(SCENARIO)},
        group="",
        name="Seed 4: growth",
        page="detail",
        focus="walk-3",
    )
]

# the "Report" button, with the extra "report" (dash-reportbuilder)
try:
    from dash_cockpit import report

    REPORT = report.plugin()
except ImportError:
    REPORT = None

app = dash_cockpit.build(
    SCENARIO,
    title="Random walk: pages",
    start=START,
    pages=PAGES,
    grid=grid.plugin(["board"]),
    page_links="sidebar",
    regions={"walk-1": "left"},
    # named presets in memory (gone on a restart); Ctrl+K or Cmd+K opens the palette
    presets=presets.plugin(presets.MemoryStore(SHIPPED)),
    report=REPORT,
    palette=palette.plugin(),
)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", "8050")))
