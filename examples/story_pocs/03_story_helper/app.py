"""A pure-Python `story(steps)` helper on Scrollama: two stories on one page, no per-story JS.

Run: uv run --no-project --with dash --with plotly python app.py, then open http://127.0.0.1:8053.
Scrollama is loaded from jsdelivr (needs internet). The helper is in story.py; the
generic glue in assets/story.js. The data are synthetic.
"""

import plotly.graph_objects as go
from dash import Dash, html
from story import SCROLLAMA, Step, story

REGIONS = ["Norway", "USA", "Kazakhstan", "Nigeria", "Libya", "Other"]
SHARE = [31, 22, 14, 11, 9, 13]
YEARS = list(range(2016, 2025))
TOTAL = [100, 102, 99, 97, 81, 88, 112, 104, 101]
BASE = "#B4B2A9"
ACCENT = "#D85A30"


def bars(highlight: set[str] | None = None, title: str = "") -> dict:
    """Return a bar chart of shares, with some regions in the accent colour."""
    colours = [ACCENT if highlight and r in highlight else BASE for r in REGIONS]
    fig = go.Figure(go.Bar(x=SHARE, y=REGIONS, orientation="h", marker_color=colours))
    fig.update_layout(
        title=title, xaxis_title="share of oil content, %", yaxis_autorange="reversed"
    )
    return style(fig)


def line(mark: tuple[int, int] | None = None, title: str = "") -> dict:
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


def style(fig: go.Figure) -> dict:
    """Apply one plain style and return the figure as a dict."""
    fig.update_layout(
        template="simple_white",
        margin={"l": 90, "r": 20, "t": 60, "b": 50},
        font={"size": 14},
    )
    return fig.to_dict()


app = Dash(__name__, external_scripts=[SCROLLAMA])
app.title = "story() helper"

ORIGINS = [
    Step(
        "Where does the oil come from?",
        "Follow the crude oil upstream of Swiss final demand.",
        bars(title="Origin of the oil content"),
    ),
    Step(
        "Two suppliers dominate",
        "Norway and the USA together account for about half.",
        bars({"Norway", "USA"}, "Norway and the USA: about half"),
    ),
    Step(
        "The tail is long",
        "Three more producers each add a tenth or more.",
        bars({"Kazakhstan", "Nigeria", "Libya"}, "Three mid-size suppliers"),
    ),
]
OVER_TIME = [
    Step(
        "Over time, the total is stable",
        "Apart from one year, it moves within a few percent.",
        line(title="Total oil content over time"),
    ),
    Step(
        "Except for 2020",
        "In 2020 it fell by almost a fifth, then came back in 2022.",
        line((2020, 2021), "2020: the exception"),
    ),
]

app.layout = html.Div(
    className="page",
    children=[
        html.Header(
            [
                html.H1("Oil in Swiss final demand"),
                html.P("An article with two scrolly sections."),
            ]
        ),
        story(app, "origins", ORIGINS),
        html.P(
            className="between",
            children="Ordinary text between the two stories scrolls as usual.",
        ),
        story(app, "time", OVER_TIME, side="left"),
        html.Footer(html.P("End of the article.")),
    ],
)

if __name__ == "__main__":
    app.run(debug=False, port=8053)
