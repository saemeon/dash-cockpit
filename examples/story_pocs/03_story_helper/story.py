"""A reusable `story(steps)` helper: one call gives the layout and registers its callback.

The scroll watching is done by Scrollama (a small JS library, loaded from a CDN) through
the generic assets/story.js, which serves any number of stories on a page. The author
writes only Python: a list of `Step`s.
"""

from dataclasses import dataclass

from dash import Dash, Input, Output, State, dcc, html

SCROLLAMA = "https://cdn.jsdelivr.net/npm/scrollama@3.2.0/build/scrollama.min.js"


@dataclass(frozen=True)
class Step:
    """One step: a heading, a text and the figure shown while it is active."""

    title: str
    text: str
    figure: dict


def story(app: Dash, name: str, steps: list[Step], *, side: str = "right") -> html.Div:
    """Return the layout of a story and register the callback that swaps its figure.

    Parameters
    ----------
    app
        The Dash app; its callback is registered here.
    name
        Unique name of the story on the page; it prefixes the component ids.
    steps
        The steps, in reading order.
    side
        Side of the sticky chart: "right" or "left".
    """
    step_id, figures_id, chart_id = f"{name}-step", f"{name}-figures", f"{name}-chart"
    app.clientside_callback(
        "function (step, figures) { return figures[step] || window.dash_clientside.no_update; }",
        Output(chart_id, "figure"),
        Input(step_id, "data"),
        State(figures_id, "data"),
    )
    text = html.Div(
        className="story-text",
        children=[
            html.Section(
                className="story-step",
                **{"data-step": str(i)},
                children=[html.H2(s.title), html.P(s.text)],
            )
            for i, s in enumerate(steps)
        ],
    )
    chart = html.Div(
        className="story-sticky",
        children=dcc.Graph(
            id=chart_id, figure=steps[0].figure, config={"displayModeBar": False}
        ),
    )
    layout = html.Div(
        className=f"story story-{side}",
        **{"data-store": step_id},
        children=[
            dcc.Store(id=step_id, data=0),
            dcc.Store(id=figures_id, data=[s.figure for s in steps]),
            text,
            chart,
        ],
    )
    return layout
