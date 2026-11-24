"""A story as one self-contained HTML file: text, figures, script and CSS, no server.

Imports no Dash. plotly.js is taken from the installed plotly package (inline) or
named by its version (CDN).
"""

import html
import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Literal

from dash_cockpit.core.elements import Element
from dash_cockpit.core.shared import Memo
from dash_cockpit.story import core
from dash_cockpit.story.core import MODES, Step

#: The labels of the modes in the switch.
MODE_LABELS = {"swap": "Swap", "morph": "Morph", "snap": "Snap", "stepper": "Stepper"}


def _json_in_html(obj: object) -> str:
    """Return strict JSON (no NaN) that is safe inside an HTML element (no ``</``, no ``<!--``)."""
    text = json.dumps(obj, separators=(",", ":"), allow_nan=False)
    return text.replace("<", "\\u003c")


class _Figures:
    """The figures of the file, collected while the panels are written."""

    def __init__(self) -> None:
        self.found: list[dict] = []

    def add(self, figure: object) -> int:
        self.found.append(core.figure_dict(figure))
        return len(self.found) - 1

    def html(self, index: int) -> str:
        """Return the figure's JSON, in an element of its own: one that cannot be read spoils no other."""
        data = _json_in_html(self.found[index])
        return (
            f'<script type="application/json" class="ck-story-figure-data" '
            f'data-figure="{index}">{data}</script>'
        )


def element_html(element: object, figures: _Figures, depth: int = 0) -> str:
    """Return the HTML of one element: a figure placeholder, a table, a text or a note, with its title, caption and ``info`` (text under it)."""
    if not isinstance(element, Mapping):
        return '<p class="ck-story-note">An element that cannot be read.</p>'
    kind = element.get("kind")
    data = element.get("data")
    title = element.get("title")
    caption = element.get("caption")
    if kind == "figure" and isinstance(data, Mapping):
        k = figures.add(data)
        body = f'<div class="ck-story-figure" data-figure="{k}"></div>{figures.html(k)}'
    elif kind == "table" and isinstance(data, Mapping):
        head = "".join(
            f"<th>{html.escape(str(c))}</th>" for c in data.get("columns", [])
        )
        rows = "".join(
            "<tr>" + "".join(f"<td>{html.escape(_cell(v))}</td>" for v in row) + "</tr>"
            for row in data.get("rows", [])
        )
        body = f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"
    elif kind == "text":
        body = f"<p>{html.escape(str(data))}</p>"
    elif kind == "note":
        body = f'<p class="ck-story-note">{html.escape(str(data))}</p>'
    elif kind in ("columns", "stack") and isinstance(data, list) and depth < 4:
        direction = "row" if kind == "columns" else "column"
        parts = [
            "".join(element_html(e, figures, depth + 1) for e in group)
            for group in data
            if isinstance(group, list)
        ]
        inner = "".join(f'<div style="flex:1;min-width:0">{p}</div>' for p in parts)
        body = f'<div style="display:flex;flex-direction:{direction};gap:1rem">{inner}</div>'
    else:
        body = f'<p class="ck-story-note">Not shown in a file: {html.escape(str(kind))}.</p>'
    top = f"<h3>{html.escape(str(title))}</h3>" if title else ""
    bottom = (
        f'<p class="ck-story-note">{html.escape(str(caption))}</p>' if caption else ""
    )
    # the screen's (i): the text under the element
    info = element.get("info")
    if isinstance(info, str) and info:
        bottom += f'<p class="ck-story-info">{html.escape(info)}</p>'
    return top + body + bottom


def _cell(value: object) -> str:
    return "" if value is None else str(value)


def plotly_script(plotly: Literal["cdn", "inline"]) -> str:
    """Return the script tag that loads plotly.js, from the CDN (needs internet) or inline."""
    from plotly import offline  # plotly comes with Dash; imported only to write a file

    if plotly == "inline":
        return f"<script>{offline.get_plotlyjs()}</script>"
    if plotly == "cdn":
        version = offline.get_plotlyjs_version()
        return f'<script src="https://cdn.plot.ly/plotly-{version}.min.js"></script>'
    raise ValueError(f"plotly must be 'cdn' or 'inline', not {plotly!r}")


def mode_switch(mode: str) -> str:
    """Return the select that switches the mode."""
    options = "".join(
        f'<option value="{m}"{" selected" if m == mode else ""}>{MODE_LABELS[m]}</option>'
        for m in MODES
    )
    return f'<label>Mode<select class="ck-story-mode">{options}</select></label>'


def story_html(
    steps: Iterable[Step],
    *,
    backends: object = None,
    title: str = "",
    mode: str = "swap",
    switch: bool = True,
    theme: str | None = None,
    name: str = "",
) -> str:
    """Return the story's root element as HTML (without plotly.js, the script and the CSS).

    Parameters are those of ``to_html``.
    """
    found = core.check(steps, mode, name)
    by_id = core.as_backends(backends)
    memo = Memo(64)
    figures = _Figures()
    texts, panels, dots = [], [], []
    for i, step in enumerate(found):
        elements: list[Element] = core.elements(step, by_id, memo=memo, theme=theme)
        tag = core.anchor(step, i, name)
        body = "".join(f"<p>{html.escape(p)}</p>" for p in core.paragraphs(step.text))
        texts.append(
            f'<section class="ck-story-step" id="{tag}" data-step="{i}">'
            f"<h2>{html.escape(step.heading)}</h2>{body}</section>"
        )
        inner = "".join(element_html(e, figures) for e in elements)
        panels.append(f'<div class="ck-story-panel" data-step="{i}">{inner}</div>')
        label = html.escape(step.label or str(i + 1))
        dots.append(
            f'<button class="ck-story-dot" title="{html.escape(step.heading)}">{label}</button>'
        )
    bar = f"<h1>{html.escape(title)}</h1>" + (mode_switch(mode) if switch else "")
    nav = (
        '<button class="ck-story-back">Back</button>'
        + "".join(dots)
        + '<button class="ck-story-next">Next</button>'
    )
    page = (
        f'<div class="ck-story" data-mode="{mode}">'
        f'<div class="ck-story-bar">{bar}</div>'
        f'<div class="ck-story-nav">{nav}</div>'
        f'<div class="ck-story-body"><div class="ck-story-text">{"".join(texts)}</div>'
        f'<div class="ck-story-stage">{"".join(panels)}<div class="ck-story-morph"></div></div></div>'
        "</div>"
    )
    return page


def to_html(
    steps: Iterable[Step],
    path: str | Path | None = None,
    *,
    backends: object = None,
    title: str = "",
    mode: str = "swap",
    switch: bool = True,
    plotly: Literal["cdn", "inline"] = "cdn",
    theme: str | None = None,
    name: str = "",
) -> str:
    """Return a story as one self-contained HTML page, and write it to ``path`` if given.

    Every step is drawn when the page is written: a tile's view runs here, and the file
    holds its result.

    Parameters
    ----------
    steps
        The steps, in reading order.
    path
        The file to write; None: only return the page.
    backends
        The backends that draw the steps' tiles: a backend, a list of them, or a
        mapping of id to backend.
    title
        The page's title, also shown above the story.
    mode
        How the story is shown first, one of ``MODES``.
    switch
        If True, the page has a select that switches the mode.
    plotly
        Where plotly.js comes from: ``"cdn"`` (a small file that needs internet) or
        ``"inline"`` (about 5 MB, works offline).
    theme
        The colour scheme the tiles are drawn in, ``"light"`` or ``"dark"``; None:
        light.
    name
        The story's name, needed only when a page holds several stories: it prefixes
        the default anchors (``<name>-step-1``).
    """
    root = story_html(
        steps,
        backends=backends,
        title=title,
        mode=mode,
        switch=switch,
        theme=theme,
        name=name,
    )
    page = (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)}</title>\n"
        f"<style>{(core.STATIC / 'story.css').read_text(encoding='utf-8')}</style>\n"
        f"{plotly_script(plotly)}\n</head>\n"
        f'<body class="ck-story-page">\n{root}\n'
        f"<script>{(core.STATIC / 'story.js').read_text(encoding='utf-8')}</script>\n"
        "</body>\n</html>\n"
    )
    if path is not None:
        Path(path).write_text(page, encoding="utf-8")
    return page
