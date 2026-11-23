"""A story as a Dash page: the same steps, script and CSS as the HTML file.

The steps are drawn once, when the layout is made (a tile's view runs then), with the
kit's renderers. No callback: the script in ``static/`` switches the panels.
"""

import json
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from dash import Dash, dcc, html

from dash_cockpit.core.saved import encode_link
from dash_cockpit.core.shared import Memo
from dash_cockpit.kit.renderers import RENDERERS, render_elements, with_kinds
from dash_cockpit.story import core
from dash_cockpit.story.core import MODES, Step
from dash_cockpit.story.html import MODE_LABELS


def layout(
    steps: Iterable[Step],
    *,
    backends: object = None,
    title: str = "",
    mode: str = "swap",
    switch: bool = True,
    cockpit: str | None = None,
    elements: Mapping[str, Callable] | None = None,
    theme: str | None = None,
) -> html.Div:
    """Return the story as a Dash component.

    Parameters
    ----------
    steps
        The steps, in reading order.
    backends
        The backends that draw the steps' tiles: a backend, a list of them, or a
        mapping of id to backend.
    title
        The title shown above the story.
    mode
        How the story is shown first, one of ``MODES``.
    switch
        If True, the page has a select that switches the mode.
    cockpit
        The address of a cockpit app with the same backends; a step with a tile then
        links to it (``<cockpit>?s=<token>``). None: no link.
    elements
        A project's element kinds: ``kind -> function(element, id) -> component``,
        merged over the kit's renderers.
    theme
        The colour scheme the tiles are drawn in, ``"light"`` or ``"dark"``; None:
        light.
    """
    found = core.check(steps, mode)
    by_id = core.as_backends(backends)
    renderers = with_kinds(elements) if elements else RENDERERS
    memo = Memo(64)
    texts, panels, keyframes, dots = [], [], [], []
    for i, step in enumerate(found):
        drawn = core.elements(step, by_id, memo=memo, theme=theme)
        keyframes.append(core.keyframe(drawn))
        body: list[Any] = [html.P(p) for p in core.paragraphs(step.text)]
        if cockpit is not None and step.tile is not None:
            query = encode_link(core.state_of(step.tile, by_id), by_id)
            body.append(
                html.A("Open in the cockpit ↗", href=cockpit + query, target="_blank")
            )
        texts.append(
            html.Section(
                [html.H2(step.heading), *body],
                id=core.anchor(step, i),
                className="ck-story-step",
                **{"data-step": str(i)},
            )
        )
        components = render_elements(
            drawn, f"story-{i}", renderers=renderers, theme=theme
        )
        panels.append(
            html.Div(components, className="ck-story-panel", **{"data-step": str(i)})
        )
        dots.append(
            html.Button(
                step.label or str(i + 1), className="ck-story-dot", title=step.heading
            )
        )
    bar: list = [html.H1(title)]
    if switch:
        bar.append(
            html.Label(
                [
                    "Mode",
                    html.Select(
                        [
                            html.Option(MODE_LABELS[m], value=m, selected=m == mode)
                            for m in MODES
                        ],
                        className="ck-story-mode",
                    ),
                ]
            )
        )
    root = html.Div(
        [
            html.Div(bar, className="ck-story-bar"),
            html.Div(
                [
                    html.Button("Back", className="ck-story-back"),
                    *dots,
                    html.Button("Next", className="ck-story-next"),
                ],
                className="ck-story-nav",
            ),
            html.Div(
                [
                    html.Div(texts, className="ck-story-text"),
                    html.Div(
                        [*panels, html.Div(className="ck-story-morph")],
                        className="ck-story-stage",
                    ),
                ],
                className="ck-story-body",
            ),
            # read by the script; a hidden <pre>, since Dash draws no inert <script>
            html.Pre(
                json.dumps(keyframes, separators=(",", ":")),
                className="ck-story-frames",
                hidden=True,
            ),
        ],
        className="ck-story",
        **{"data-mode": mode},
    )
    return root


def app(
    steps: Iterable[Step],
    *,
    backends: object = None,
    title: str = "",
    mode: str = "swap",
    switch: bool = True,
    cockpit: str | None = None,
    elements: Mapping[str, Callable] | None = None,
    **kwargs: Any,  # noqa: ANN401 (passed on to Dash, whose keywords vary)
) -> Dash:
    """Return a Dash app that shows one story.

    Parameters are those of ``layout``; further keyword arguments go to ``Dash``.
    """
    story = layout(
        steps,
        backends=backends,
        title=title,
        mode=mode,
        switch=switch,
        cockpit=cockpit,
        elements=elements,
    )
    dash_app = Dash(__name__, title=title or "Story", **kwargs)
    css = (core.STATIC / "story.css").read_text(encoding="utf-8")
    script = (core.STATIC / "story.js").read_text(encoding="utf-8")
    dash_app.index_string = (
        dash_app.index_string.replace("</head>", f"<style>{css}</style></head>")
        .replace("<body>", '<body class="ck-story-page">')
        .replace("</body>", f"<script>{script}</script></body>")
    )
    dash_app.layout = html.Div([dcc.Location(id="ck-story-url"), story])
    return dash_app
