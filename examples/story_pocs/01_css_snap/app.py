"""Scrollytelling without JavaScript: full-screen sections that snap, each with its own chart.

Run: uv run --no-project --with dash --with plotly python app.py, then open http://127.0.0.1:8051.
No custom JS and no callback. CSS scroll-snap stops the page at each step; CSS
scroll-driven animations (`animation-timeline: view()`) fade the text and chart in.
The data are synthetic.
"""

import plotly.graph_objects as go
from dash import Dash, dcc, html

REGIONS = ["Norway", "USA", "Kazakhstan", "Nigeria", "Libya", "Other"]
SHARE = [31, 22, 14, 11, 9, 13]
YEARS = list(range(2016, 2025))
TOTAL = [100, 102, 99, 97, 81, 88, 112, 104, 101]
BASE = "#B4B2A9"
ACCENT = "#D85A30"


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
app.title = "Scroll-snap, no JS"
app.layout = html.Main(
    [
        html.Section(
            className="snap",
            id=f"step-{i}",
            children=[
                html.Div(
                    className="text",
                    children=[
                        html.Small(f"{i + 1} / {len(STEPS)}"),
                        html.H2(h),
                        html.P(p),
                    ],
                ),
                html.Div(
                    className="chart",
                    children=dcc.Graph(figure=fig, config={"displayModeBar": False}),
                ),
            ],
        )
        for i, (h, p, fig) in enumerate(STEPS)
    ]
)

if __name__ == "__main__":
    app.run(debug=False, port=8051)
