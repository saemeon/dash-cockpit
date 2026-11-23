"""An isolated story core with two thin adapters: a report recipe to one HTML file, and a Dash page.

Run: uv run --no-project --with dash --with plotly python app.py
It writes story_cdn.html and story_inline.html next to this file (open them as files, no
server), then serves the same steps as a Dash page on http://127.0.0.1:8056.
The core (story_core/) imports no Dash; its JS and CSS are the Dash page's assets too.
The data are synthetic.
"""

from pathlib import Path

import plotly.graph_objects as go
from dash import Dash, Input, Output, State, dcc, html
import story_core
from story_core import Step

REGIONS = ["Norway", "USA", "Kazakhstan", "Nigeria", "Libya", "Other"]
SHARE = [31, 22, 14, 11, 9, 13]
YEARS = list(range(2016, 2025))
TOTAL = [100, 102, 99, 97, 81, 88, 112, 104, 101]
BASE = "#B4B2A9"
ACCENT = "#D85A30"
HERE = Path(__file__).parent


def bars(highlight: set[str] | None = None, title: str = "") -> go.Figure:
    """Return a bar chart of shares, with some regions in the accent colour."""
    colours = [ACCENT if highlight and r in highlight else BASE for r in REGIONS]
    fig = go.Figure(go.Bar(x=SHARE, y=REGIONS, orientation="h", marker_color=colours))
    fig.update_layout(
        title=title, xaxis_title="share of oil content, %", yaxis_autorange="reversed"
    )
    return style(fig)


def line(mark: tuple[int, int] | None = None, title: str = "") -> go.Figure:
    """Return a line of the total over time, optionally with a shaded period."""
    fig = go.Figure(
        go.Scatter(x=YEARS, y=TOTAL, mode="lines+markers", line_color=ACCENT)
    )
    if mark:
        fig.add_vrect(
            x0=mark[0] - 0.4,
            x1=mark[1] + 0.4,
            fillcolor=ACCENT,
            opacity=0.12,
            line_width=0,
        )
    fig.update_layout(title=title, yaxis_title="index, 2016 = 100")
    return style(fig)


def style(fig: go.Figure) -> go.Figure:
    """Apply one plain style."""
    fig.update_layout(
        template="simple_white",
        margin={"l": 90, "r": 20, "t": 60, "b": 50},
        font={"size": 14},
    )
    return fig


# ------------------------------------------------- adapter (a): a report recipe -> HTML

# A mock of a dash-reportbuilder report: an ordered list of element dicts, in the shape
# of its `to_dict` (type heading, paragraph, figure, page_break).
RECIPE = [
    {"type": "heading", "level": 2, "text": "Where does the oil come from?"},
    {
        "type": "paragraph",
        "text": "Follow the crude oil upstream of Swiss final demand.",
    },
    {"type": "figure", "figure": bars(title="Origin of the oil content").to_dict()},
    {"type": "heading", "level": 2, "text": "Two suppliers dominate"},
    {
        "type": "paragraph",
        "text": "Norway and the USA together account for about half.",
    },
    {
        "type": "figure",
        "figure": bars({"Norway", "USA"}, "Norway and the USA").to_dict(),
    },
    {"type": "heading", "level": 2, "text": "The tail is long"},
    {"type": "paragraph", "text": "Three more producers each add a tenth or more."},
    {"type": "paragraph", "text": "The rest is spread thin."},
    {
        "type": "figure",
        "figure": bars({"Kazakhstan", "Nigeria", "Libya"}, "Three mid-size").to_dict(),
    },
    {"type": "page_break"},
    {"type": "heading", "level": 2, "text": "Over time, the total is stable"},
    {
        "type": "paragraph",
        "text": "Apart from one year, it moves within a few percent.",
    },
    {"type": "figure", "figure": line(title="Total oil content over time").to_dict()},
    {"type": "heading", "level": 2, "text": "Except for 2020"},
    {"type": "paragraph", "text": "In 2020 it fell by almost a fifth."},
    {"type": "figure", "figure": line((2020, 2021), "2020: the exception").to_dict()},
]


def steps_from_recipe(recipe: list[dict]) -> list[Step]:
    """Return story steps from report elements: a heading starts a step.

    Paragraphs join the step's text; a figure sets its figure; a step without a figure
    keeps the one before. Other element types are skipped.
    """
    drafts: list[dict] = []
    for element in recipe:
        kind = element.get("type")
        if kind == "heading":
            figure = drafts[-1]["figure"] if drafts else None
            drafts.append({"heading": element["text"], "text": [], "figure": figure})
        elif drafts and kind == "paragraph":
            drafts[-1]["text"].append(element["text"])
        elif drafts and kind == "figure":
            drafts[-1]["figure"] = element["figure"]
    steps = [
        Step(d["heading"], "\n\n".join(d["text"]), d["figure"] or {}) for d in drafts
    ]
    return steps


# ------------------------------------------------- adapter (b): the same steps in Dash


def dash_app(steps: list[Step]) -> Dash:
    """Return a Dash app that shows `steps` with the core's JS and CSS as assets."""

    app = Dash(__name__, assets_folder=str(story_core.STATIC))
    app.title = "Story core in Dash"
    figures = [story_core.figure_dict(s.figure) for s in steps]
    app.layout = html.Div(
        className="story",
        **{"data-store": "story-step"},
        children=[
            dcc.Store(id="story-step", data=0),
            dcc.Store(id="story-figures", data=figures),
            html.Div(
                className="story-text",
                children=[
                    html.Section(
                        className="story-step",
                        **{"data-step": str(i)},
                        children=[html.H2(s.heading)]
                        + [html.P(p) for p in s.text.split("\n\n") if p],
                    )
                    for i, s in enumerate(steps)
                ],
            ),
            html.Div(
                className="story-sticky",
                children=dcc.Graph(
                    id="story-chart",
                    figure=figures[0],
                    config={"displayModeBar": False},
                ),
            ),
        ],
    )
    app.clientside_callback(
        "function (i, figures) { return figures[i] || window.dash_clientside.no_update; }",
        Output("story-chart", "figure"),
        Input("story-step", "data"),
        State("story-figures", "data"),
    )
    return app


if __name__ == "__main__":
    STEPS = steps_from_recipe(RECIPE)
    for mode in ("cdn", "inline"):
        path = story_core.to_html(
            STEPS,
            HERE / f"story_{mode}.html",
            title="Oil in Swiss final demand",
            plotly=mode,
        )
        print(f"{path.name}: {path.stat().st_size / 1024:,.0f} KB")
    dash_app(STEPS).run(debug=False, port=8056)
