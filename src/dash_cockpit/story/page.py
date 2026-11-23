"""A story as a Dash page: the same steps, script and CSS as the HTML file.

The steps are drawn once, when the layout is made (a tile's view runs then), with the
kit's renderers. No callback: the script in ``static/`` switches the panels.
"""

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
    name: str = "",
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
    name
        The story's name, needed only when a page holds several stories: it prefixes
        the default anchors (``<name>-step-1``) and the components' ids.
    """
    found = core.check(steps, mode, name)
    by_id = core.as_backends(backends)
    renderers = with_kinds(elements) if elements else RENDERERS
    memo = Memo(64)
    texts, panels, dots = [], [], []
    for i, step in enumerate(found):
        drawn = core.elements(step, by_id, memo=memo, theme=theme)
        body: list[Any] = [html.P(p) for p in core.paragraphs(step.text)]
        if cockpit is not None and step.tile is not None:
            query = encode_link(core.state_of(step.tile, by_id), by_id)
            body.append(
                html.A("Open in the cockpit ↗", href=cockpit + query, target="_blank")
            )
        texts.append(
            html.Section(
                [html.H2(step.heading), *body],
                id=core.anchor(step, i, name),
                className="ck-story-step",
                **{"data-step": str(i)},
            )
        )
        components = render_elements(
            drawn,
            f"{name}-story-{i}" if name else f"story-{i}",
            renderers=renderers,
            theme=theme,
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
    theme: str | None = None,
    name: str = "",
    dash: Mapping[str, Any] | None = None,
) -> Dash:
    """Return a Dash app that shows one story.

    The story parameters are those of ``layout`` (a test keeps the two lists alike).

    Parameters
    ----------
    steps
        The steps, in reading order.
    backends
        The backends that draw the steps' tiles: a backend, a list of them, or a
        mapping of id to backend.
    title
        The title shown above the story, and the page's title.
    mode
        How the story is shown first, one of ``MODES``.
    switch
        If True, the page has a select that switches the mode.
    cockpit
        The address of a cockpit app with the same backends; a step with a tile then
        links to it. None: no link.
    elements
        A project's element kinds, merged over the kit's renderers.
    theme
        The colour scheme the tiles are drawn in, ``"light"`` or ``"dark"``; None:
        light.
    name
        The story's name; it prefixes the default anchors and the components' ids.
    dash
        Keyword arguments for ``Dash`` (``assets_folder``, say).
    """
    story = layout(
        steps,
        backends=backends,
        title=title,
        mode=mode,
        switch=switch,
        cockpit=cockpit,
        elements=elements,
        theme=theme,
        name=name,
    )
    options: dict[str, Any] = {"title": title or "Story", **(dash or {})}
    dash_app = Dash(__name__, **options)
    css = (core.STATIC / "story.css").read_text(encoding="utf-8")
    script = (core.STATIC / "story.js").read_text(encoding="utf-8")
    dash_app.index_string = (
        dash_app.index_string.replace("</head>", f"<style>{css}</style></head>")
        .replace("<body>", '<body class="ck-story-page">')
        .replace("</body>", f"<script>{script}</script></body>")
    )
    dash_app.layout = html.Div([dcc.Location(id="ck-story-url"), story])
    return dash_app
