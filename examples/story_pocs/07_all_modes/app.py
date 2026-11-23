"""One story in all modes (swap, morph, snap, stepper), from dash_cockpit.story: figures and cockpit tiles, as a Dash page and as one HTML file.

Run from the repository: cd examples/story_pocs/07_all_modes && uv run python app.py
- http://127.0.0.1:8057: the story; the select at the top right switches the mode.
- http://127.0.0.1:8058: a cockpit with the same backend; a step with a tile links to it.
- story.html next to this file: the same story as one file (plotly.js from the CDN).
The data are synthetic.
"""

import threading
from pathlib import Path

import plotly.graph_objects as go

from dash_cockpit import build
from dash_cockpit.story import Step, Tile, app, to_html

REGIONS = ["Norway", "USA", "Kazakhstan", "Nigeria", "Libya", "Other"]
SHARE = [31, 22, 14, 11, 9, 13]
YEARS = list(range(2016, 2025))
TOTAL = [100, 102, 99, 97, 81, 88, 112, 104, 101]
BASE = "#B4B2A9"
ACCENT = "#D85A30"
STYLE = {
    "template": "simple_white",
    "margin": {"l": 90, "r": 20, "t": 30, "b": 50},
    "font": {"size": 14},
}

# ------------------------------------------------------------ a cockpit backend (mock)


def origins(values: dict, context: dict) -> list[dict]:
    """Draw the shares by origin, some regions in the accent colour."""
    colours = [ACCENT if r in values["highlight"] else BASE for r in REGIONS]
    fig = go.Figure(go.Bar(x=SHARE, y=REGIONS, orientation="h", marker_color=colours))
    fig.update_layout(
        xaxis_title="share of oil content, %",
        xaxis_range=[0, 35],
        yaxis_autorange="reversed",
        **STYLE,
    )
    table = {
        "columns": ["origin", "share"],
        "rows": [list(r) for r in zip(REGIONS, SHARE, strict=True)],
    }
    return [{"kind": "figure", "data": fig.to_plotly_json(), "table": table}]


def shares(values: dict, context: dict) -> list[dict]:
    """List the shares as a table."""
    rows = [
        [r, s] for r, s in zip(REGIONS, SHARE, strict=True) if s >= values["at_least"]
    ]
    return [
        {"kind": "text", "data": f"Origins with at least {values['at_least']} %:"},
        {"kind": "table", "data": {"columns": ["origin", "share, %"], "rows": rows}},
    ]


def total(values: dict, context: dict) -> list[dict]:
    """Draw the total over time, 2020-21 marked on request."""
    fig = go.Figure(
        go.Scatter(x=YEARS, y=TOTAL, mode="lines+markers", line_color=ACCENT)
    )
    shade = 0.15 if values["mark"] else 0.0
    fig.add_vrect(x0=2019.6, x1=2021.4, fillcolor=ACCENT, opacity=shade, line_width=0)
    fig.update_layout(
        yaxis_title="index, 2016 = 100",
        xaxis_range=[2015.5, 2024.5],
        yaxis_range=[70, 120],
        **STYLE,
    )
    return [{"kind": "figure", "data": fig.to_plotly_json()}]


BACKEND = {
    "id": "oil",
    "title": "Oil in Swiss final demand",
    "views": {
        "origins": {
            "label": "Origins",
            "run": origins,
            "controls": [
                {
                    "key": "highlight",
                    "label": "Highlight",
                    "kind": "checklist",
                    "options": REGIONS,
                    "default": [],
                }
            ],
        },
        "shares": {
            "label": "Shares",
            "run": shares,
            "controls": [
                {
                    "key": "at_least",
                    "label": "At least (%)",
                    "kind": "slider",
                    "min": 0,
                    "max": 30,
                    "step": 1,
                    "default": 10,
                }
            ],
        },
        "total": {
            "label": "Total",
            "run": total,
            "controls": [
                {
                    "key": "mark",
                    "label": "Mark 2020",
                    "kind": "switch",
                    "default": False,
                }
            ],
        },
    },
}

# ------------------------------------------------------------ the story


def intro() -> go.Figure:
    """Return the bars at zero, so that morph grows them in the next step."""
    fig = go.Figure(
        go.Bar(
            x=[0] * len(REGIONS), y=REGIONS, orientation="h", marker_color=[BASE] * 6
        )
    )
    fig.update_layout(
        xaxis_title="share of oil content, %",
        xaxis_range=[0, 35],
        yaxis_autorange="reversed",
        **STYLE,
    )
    return fig


STEPS = [
    Step(
        "Where does the oil in Swiss consumption come from?",
        "Follow the crude oil upstream of everything Swiss households, firms and "
        "government finally buy.",
        figure=intro(),
        label="Start",
    ),
    Step(
        "Six origins",
        "This step is a cockpit tile: the view runs with these values, and the link "
        "opens it in the cockpit.",
        tile=Tile("oil", "origins"),
        label="Origins",
    ),
    Step(
        "Two suppliers dominate",
        "Norway and the USA together account for about half of the oil content.",
        tile=Tile("oil", "origins", {"highlight": ["Norway", "USA"]}),
        label="Two",
    ),
    Step(
        "The tail is long",
        "Three more producers each add a tenth or more; the rest is spread thin.",
        tile=Tile("oil", "origins", {"highlight": ["Kazakhstan", "Nigeria", "Libya"]}),
        label="Tail",
    ),
    Step(
        "In numbers",
        "A step need not be a chart: this tile gives a text and a table. In morph mode "
        "the chart stays on the last figure.",
        tile=Tile("oil", "shares", {"at_least": 10}),
        label="Table",
    ),
    Step(
        "Over time, the total is stable",
        "Apart from one year, the oil content of Swiss demand moves within a few "
        "percent.",
        tile=Tile("oil", "total"),
        label="Time",
    ),
    Step(
        "Except for 2020",
        "In 2020 it fell by almost a fifth, then came back in 2022.",
        tile=Tile("oil", "total", {"mark": True}),
        label="2020",
        anchor="covid",
    ),
]

HERE = Path(__file__).parent
STORY_PORT, COCKPIT_PORT = 8057, 8058

if __name__ == "__main__":
    to_html(
        STEPS, HERE / "story.html", backends=BACKEND, title="Oil in Swiss final demand"
    )
    cockpit = build(BACKEND, title="Oil cockpit")
    threading.Thread(
        target=lambda: cockpit.run(debug=False, port=COCKPIT_PORT), daemon=True
    ).start()
    story = app(
        STEPS,
        backends=BACKEND,
        title="Oil in Swiss final demand",
        cockpit=f"http://127.0.0.1:{COCKPIT_PORT}/",
    )
    story.run(debug=False, port=STORY_PORT)
