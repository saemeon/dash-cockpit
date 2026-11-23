"""Scrollytelling proof of concept in Dash: a sticky chart that changes as text steps scroll past.

Run: uv run --no-project --with dash --with plotly python app.py, then open http://127.0.0.1:8050.
The data are synthetic. Each step is a precomputed figure; the browser switches them
(assets/scrolly.js watches the steps, a clientside callback swaps the figure).
"""

import plotly.graph_objects as go
from dash import Dash, Input, Output, State, dcc, html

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


STEPS = [
    (
        "Where does the oil in Swiss consumption come from?",
        "Follow the crude oil upstream of everything Swiss households, firms and government finally buy.",
        bars(title="Origin of the oil content"),
    ),
    (
        "Two suppliers dominate",
        "Norway and the USA together account for about half of the oil content.",
        bars({"Norway", "USA"}, "Norway and the USA: about half"),
    ),
    (
        "The tail is long",
        "Three more producers each add a tenth or more; the rest is spread thin.",
        bars({"Kazakhstan", "Nigeria", "Libya"}, "Three mid-size suppliers"),
    ),
    (
        "Over time, the total is stable",
        "Apart from one year, the oil content of Swiss demand moves within a few percent.",
        line(title="Total oil content over time"),
    ),
    (
        "Except for 2020",
        "In 2020 it fell by almost a fifth, then came back in 2022.",
        line((2020, 2021), "2020: the exception"),
    ),
]

app = Dash(__name__)
app.title = "Scrollytelling POC"
app.layout = html.Div(
    className="scrolly",
    children=[
        dcc.Store(id="step", data=0),
        dcc.Store(id="figures", data=[s[2] for s in STEPS]),
        html.Div(
            className="text",
            children=[html.Div(className="spacer")]
            + [
                html.Section(
                    className="step",
                    **{"data-step": str(i)},
                    children=[html.H2(h), html.P(p)],
                )
                for i, (h, p, _) in enumerate(STEPS)
            ]
            + [html.Div(className="spacer")],
        ),
        html.Div(
            className="sticky",
            children=dcc.Graph(
                id="chart", figure=STEPS[0][2], config={"displayModeBar": False}
            ),
        ),
    ],
)

app.clientside_callback(
    """
    function (step, figures) {
        return figures[step] || window.dash_clientside.no_update;
    }
    """,
    Output("chart", "figure"),
    Input("step", "data"),
    State("figures", "data"),
)

if __name__ == "__main__":
    app.run(debug=False, port=8050)
