"""Scrollytelling driven by continuous scroll progress: the chart morphs between steps as you scroll.

Run: uv run --no-project --with dash --with plotly python app.py, then open http://127.0.0.1:8052.
The scroll position becomes a real number t (2.0 = step 3 is in the middle of the screen,
2.5 = halfway to step 4). JS writes t into the store "t"; one clientside callback blends the
two nearest keyframes: numbers and colours of matching figures are interpolated (bars
grow and change colour), and where the figure type changes the new figure is drawn on
(the line grows year by year). No Plotly transitions, so an interrupted scroll cannot
leave the chart half-drawn: every t gives one complete figure.
The data are synthetic.
"""

import plotly.graph_objects as go
from dash import ClientsideFunction, Dash, Input, Output, State, dcc, html

REGIONS = ["Norway", "USA", "Kazakhstan", "Nigeria", "Libya", "Other"]
SHARE = [31, 22, 14, 11, 9, 13]
YEARS = list(range(2016, 2025))
TOTAL = [100, 102, 99, 97, 81, 88, 112, 104, 101]
BASE = "#B4B2A9"
ACCENT = "#D85A30"


def bars(
    highlight: set[str] | None = None, title: str = "", scale: float = 1.0
) -> dict:
    """Return a bar chart of shares; fixed axis range so that morphs do not rescale."""
    colours = [ACCENT if highlight and r in highlight else BASE for r in REGIONS]
    fig = go.Figure(
        go.Bar(
            x=[s * scale for s in SHARE],
            y=REGIONS,
            orientation="h",
            marker_color=colours,
        )
    )
    fig.update_layout(
        title=title,
        xaxis_title="share of oil content, %",
        xaxis_range=[0, 35],
        yaxis_autorange="reversed",
    )
    return style(fig)


def line(shade: float = 0.0, title: str = "") -> dict:
    """Return the total over time with the 2020-21 band at opacity `shade` (0 hides it)."""
    fig = go.Figure(
        go.Scatter(x=YEARS, y=TOTAL, mode="lines+markers", line_color=ACCENT)
    )
    fig.add_vrect(x0=2019.6, x1=2021.4, fillcolor=ACCENT, opacity=shade, line_width=0)
    fig.update_layout(
        title=title,
        yaxis_title="index, 2016 = 100",
        xaxis_range=[2015.5, 2024.5],
        yaxis_range=[70, 120],
    )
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
        bars(title="Origin of the oil content", scale=0.0),
    ),
    (
        "Six origins",
        "Scroll slowly: the bars grow with the scroll position, not on a timer.",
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
        "The line is drawn year by year as you scroll. Apart from one year, it moves within a few percent.",
        line(title="Total oil content over time"),
    ),
    (
        "Except for 2020",
        "In 2020 it fell by almost a fifth, then came back in 2022.",
        line(0.15, "2020: the exception"),
    ),
]

app = Dash(__name__)
app.title = "Progress-driven morph"
app.layout = html.Div(
    className="scrolly",
    children=[
        dcc.Store(id="t", data=0),
        dcc.Store(id="frames", data=[s[2] for s in STEPS]),
        html.Div(
            className="text",
            children=[html.Div(className="spacer")]
            + [
                html.Section(className="step", children=[html.H2(h), html.P(p)])
                for h, p, _ in STEPS
            ]
            + [html.Div(className="spacer")],
        ),
        html.Div(
            className="sticky",
            children=[
                dcc.Graph(
                    id="chart", figure=STEPS[0][2], config={"displayModeBar": False}
                ),
                html.Code(id="readout", className="readout"),
            ],
        ),
    ],
)

app.clientside_callback(
    ClientsideFunction("story", "blend"),
    Output("chart", "figure"),
    Output("readout", "children"),
    Input("t", "data"),
    State("frames", "data"),
)

if __name__ == "__main__":
    app.run(debug=False, port=8052)
