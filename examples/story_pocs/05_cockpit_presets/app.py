"""Each story step is a cockpit state: the server runs the backend, every step is linkable and opens in a cockpit.

Run: uv run --no-project --with dash --with plotly python app.py, then open http://127.0.0.1:8055.
A step holds control values, not a figure. On scroll the server calls the backend's
`run(values, context)` (a mock of the dash-cockpit contract) with the step's values. The
URL hash follows the step (#step-3), so a copied link opens the story at that step.
"Open in cockpit" opens the step's state in an editable cockpit page (`/cockpit?s=`, a
mock of the dash-cockpit link token), and the cockpit shows the values as a new step.
The data are synthetic.
"""

import base64
import json
import time

import plotly.graph_objects as go
from dash import Dash, Input, Output, State, dcc, html

REGIONS = ["Norway", "USA", "Kazakhstan", "Nigeria", "Libya", "Other"]
SHARE = [31, 22, 14, 11, 9, 13]
YEARS = list(range(2016, 2025))
TOTAL = [100, 102, 99, 97, 81, 88, 112, 104, 101]
BASE = "#B4B2A9"
ACCENT = "#D85A30"

# ------------------------------------------------------------------ the backend (mock)

DEFAULTS = {"view": "origins", "highlight": [], "mark": None, "delay": 0.3}


def run(values: dict, context: dict) -> go.Figure:
    """Draw the oil backend for `values`; a pause stands in for real computation."""
    v = {**DEFAULTS, **values}
    time.sleep(v["delay"])
    if v["view"] == "origins":
        colours = [ACCENT if r in v["highlight"] else BASE for r in REGIONS]
        fig = go.Figure(
            go.Bar(x=SHARE, y=REGIONS, orientation="h", marker_color=colours)
        )
        fig.update_layout(
            xaxis_title="share of oil content, %", yaxis_autorange="reversed"
        )
    else:
        fig = go.Figure(
            go.Scatter(x=YEARS, y=TOTAL, mode="lines+markers", line_color=ACCENT)
        )
        if v["mark"]:
            fig.add_vrect(
                x0=v["mark"][0] - 0.4,
                x1=v["mark"][1] + 0.4,
                fillcolor=ACCENT,
                opacity=0.12,
                line_width=0,
            )
        fig.update_layout(yaxis_title="index, 2016 = 100")
    fig.update_layout(
        template="simple_white",
        margin={"l": 90, "r": 20, "t": 30, "b": 50},
        font={"size": 14},
        title=context.get("title", ""),
    )
    return fig


def token(values: dict) -> str:
    """Return a link token for `values` (mock of dash-cockpit's `?s=`)."""
    raw = json.dumps(
        {"v": 1, "backend": "oil", "values": values}, separators=(",", ":")
    )
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def read_token(text: str) -> dict:
    """Return the values of a link token; anything unreadable gives the defaults."""
    try:
        data = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
        values = data["values"] if data.get("v") == 1 else {}
    except (ValueError, KeyError, TypeError, AttributeError):
        values = {}
    if not isinstance(values, dict):
        values = {}
    out = dict(DEFAULTS)
    if values.get("view") in ("origins", "time"):
        out["view"] = values["view"]
    if isinstance(values.get("highlight"), list):
        out["highlight"] = [r for r in values["highlight"] if r in REGIONS]
    mark = values.get("mark")
    if (
        isinstance(mark, list)
        and len(mark) == 2
        and all(isinstance(y, int) and 2016 <= y <= 2024 for y in mark)
    ):
        out["mark"] = sorted(mark)
    return out


# ------------------------------------------------------------------ the story

STEPS = [
    (
        "Where does the oil in Swiss consumption come from?",
        "Follow the crude oil upstream of everything Swiss households, firms and government finally buy.",
        {"view": "origins"},
    ),
    (
        "Two suppliers dominate",
        "Norway and the USA together account for about half of the oil content.",
        {"view": "origins", "highlight": ["Norway", "USA"]},
    ),
    (
        "The tail is long",
        "Three more producers each add a tenth or more; the rest is spread thin.",
        {"view": "origins", "highlight": ["Kazakhstan", "Nigeria", "Libya"]},
    ),
    (
        "Over time, the total is stable",
        "Apart from one year, the oil content of Swiss demand moves within a few percent.",
        {"view": "time"},
    ),
    (
        "Except for 2020",
        "In 2020 it fell by almost a fifth, then came back in 2022.",
        {"view": "time", "mark": [2020, 2021]},
    ),
]


def story_page() -> html.Div:
    """Return the story: text steps with their cockpit links, and the sticky chart."""
    steps = [
        html.Section(
            className="step",
            id=f"step-{i + 1}",
            **{"data-step": str(i)},
            children=[
                html.H2(h),
                html.P(p),
                html.Div(
                    className="links",
                    children=[
                        html.A("Link to this step", href=f"#step-{i + 1}"),
                        html.A(
                            "Open in cockpit ↗",
                            href=f"/cockpit?s={token(values)}",
                            target="_blank",
                        ),
                    ],
                ),
            ],
        )
        for i, (h, p, values) in enumerate(STEPS)
    ]
    return html.Div(
        className="scrolly",
        children=[
            dcc.Store(id="step", data=0),
            html.Div(
                className="text",
                children=[
                    html.Div(className="spacer"),
                    *steps,
                    html.Div(className="spacer"),
                ],
            ),
            html.Div(
                className="sticky",
                children=[
                    dcc.Loading(
                        dcc.Graph(id="chart", config={"displayModeBar": False}),
                        delay_show=400,
                        overlay_style={"visibility": "visible", "opacity": 0.6},
                    ),
                    html.Code(id="state", className="readout"),
                ],
            ),
        ],
    )


def cockpit_page(values: dict) -> html.Div:
    """Return an editable cockpit with the controls set to `values`."""
    return html.Div(
        className="cockpit",
        children=[
            html.Div(
                className="controls",
                children=[
                    html.H2("Cockpit"),
                    html.Label("View"),
                    dcc.RadioItems(
                        id="c-view",
                        options={"origins": "Origins", "time": "Over time"},
                        value=values["view"],
                    ),
                    html.Label("Highlight"),
                    dcc.Checklist(
                        id="c-highlight", options=REGIONS, value=values["highlight"]
                    ),
                    html.Label("Mark years"),
                    dcc.RangeSlider(
                        id="c-mark",
                        min=2016,
                        max=2024,
                        step=1,
                        marks=None,
                        tooltip={"always_visible": True},
                        value=values["mark"] or [2016, 2016],
                    ),
                    html.Label("This state as a story step"),
                    html.Pre(id="c-json", className="readout"),
                ],
            ),
            dcc.Graph(
                id="c-chart", className="c-chart", config={"displayModeBar": False}
            ),
        ],
    )


app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "Steps as cockpit states"
app.layout = html.Div([dcc.Location(id="url", refresh=False), html.Div(id="page")])


@app.callback(
    Output("page", "children"), Input("url", "pathname"), State("url", "search")
)
def route(path: str, search: str) -> html.Div:
    """Draw the story or, under /cockpit, the cockpit with the state of the link."""
    if path == "/cockpit":
        text = (search or "").removeprefix("?s=")
        return cockpit_page(read_token(text))
    return story_page()


@app.callback(
    Output("chart", "figure"), Output("state", "children"), Input("step", "data")
)
def show_step(step: int) -> tuple[go.Figure, str]:
    """Run the backend with the values of the active step."""
    step = min(max(int(step or 0), 0), len(STEPS) - 1)
    values = STEPS[step][2]
    figure = run(values, {"title": STEPS[step][0]})
    return figure, f"step {step + 1}: run({json.dumps(values)})"


@app.callback(
    Output("c-chart", "figure"),
    Output("c-json", "children"),
    Input("c-view", "value"),
    Input("c-highlight", "value"),
    Input("c-mark", "value"),
)
def show_cockpit(
    view: str, highlight: list[str], mark: list[int]
) -> tuple[go.Figure, str]:
    """Run the backend with the cockpit's controls."""
    values = {
        "view": view,
        "highlight": highlight,
        "mark": mark if mark[0] != mark[1] else None,
    }
    return run({**values, "delay": 0}, {}), json.dumps(values, indent=1)


if __name__ == "__main__":
    app.run(debug=False, port=8055)
