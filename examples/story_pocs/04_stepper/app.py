"""No scrolling: a dmc Stepper with Back/Next buttons and arrow keys moves through the steps.

Run: uv run --no-project --with dash --with plotly --with dash-mantine-components python app.py,
then open http://127.0.0.1:8054.
For comparison with the scroll versions: the reader moves on purpose, one step at a time,
like slides. Click a step label to jump. The data are synthetic.
"""

import dash
import dash_mantine_components as dmc
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, dcc

dash._dash_renderer._set_react_version("19.2.4")  # dmc 3 needs React 19 (private API)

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
        "Origins",
        "Where does the oil in Swiss consumption come from?",
        "Follow the crude oil upstream of everything Swiss households, firms and government finally buy.",
        bars(title="Origin of the oil content"),
    ),
    (
        "Two suppliers",
        "Two suppliers dominate",
        "Norway and the USA together account for about half of the oil content.",
        bars({"Norway", "USA"}, "Norway and the USA: about half"),
    ),
    (
        "Long tail",
        "The tail is long",
        "Three more producers each add a tenth or more; the rest is spread thin.",
        bars({"Kazakhstan", "Nigeria", "Libya"}, "Three mid-size suppliers"),
    ),
    (
        "Over time",
        "Over time, the total is stable",
        "Apart from one year, the oil content of Swiss demand moves within a few percent.",
        line(title="Total oil content over time"),
    ),
    (
        "2020",
        "Except for 2020",
        "In 2020 it fell by almost a fifth, then came back in 2022.",
        line((2020, 2021), "2020: the exception"),
    ),
]

app = Dash(__name__)
app.title = "Stepper"
app.layout = dmc.MantineProvider(
    dmc.Container(
        size="xl",
        py="lg",
        children=[
            dcc.Store(id="figures", data=[s[3] for s in STEPS]),
            dcc.Store(id="texts", data=[[s[1], s[2]] for s in STEPS]),
            dmc.Stepper(
                id="stepper",
                active=0,
                size="sm",
                allowNextStepsSelect=True,
                children=[dmc.StepperStep(label=s[0]) for s in STEPS],
            ),
            dmc.Grid(
                mt="xl",
                align="center",
                children=[
                    dmc.GridCol(
                        span=4,
                        children=[
                            dmc.Title(STEPS[0][1], id="heading", order=2, fw=500),
                            dmc.Text(STEPS[0][2], id="body", size="lg", mt="sm"),
                            dmc.Group(
                                mt="xl",
                                children=[
                                    dmc.Button("Back", id="back", variant="default"),
                                    dmc.Button("Next", id="next"),
                                ],
                            ),
                            dmc.Text(
                                "Arrow keys work too.", size="sm", c="dimmed", mt="sm"
                            ),
                        ],
                    ),
                    dmc.GridCol(
                        span=8,
                        children=dcc.Graph(
                            id="chart",
                            figure=STEPS[0][3],
                            config={"displayModeBar": False},
                            style={"height": "75vh"},
                        ),
                    ),
                ],
            ),
        ],
    )
)

app.clientside_callback(
    """
    function (active, figures, texts) {
        const last = figures.length - 1;
        return [figures[active], texts[active][0], texts[active][1], active === 0, active === last];
    }
    """,
    Output("chart", "figure"),
    Output("heading", "children"),
    Output("body", "children"),
    Output("back", "disabled"),
    Output("next", "disabled"),
    Input("stepper", "active"),
    State("figures", "data"),
    State("texts", "data"),
)

if __name__ == "__main__":
    app.run(debug=False, port=8054)
