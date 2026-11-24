"""The component of each kind of element (no Mantine); an unknown kind or a failing renderer draws a note.

The containers (``columns``, ``stack``) draw what they hold through the same renderers,
the project's kinds included.
"""

import functools
import json
import logging
import traceback
import types
from collections.abc import Callable, Mapping
from typing import cast

from dash import dcc, html
from dash.development.base_component import Component

from dash_cockpit.core.elements import CONTAINERS, MAX_NESTING, Element, without_detail
from dash_cockpit.kit.ids import cid

logger = logging.getLogger("dash_cockpit")

NOTE_STYLE = {
    "color": "var(--mantine-color-dimmed, #868e96)",
    "fontSize": "0.85em",
    "margin": "4px 0",
}
#: The style of an element's head: its title, and its (i) at the right end.
HEAD_STYLE = {
    "display": "flex",
    "alignItems": "flex-start",
    "justifyContent": "space-between",
    "gap": "4px",
}
#: The background colours of a light template (plotly's default and white ones).
LIGHT = {None, "white", "#fff", "#ffffff", "rgb(255,255,255)", "rgb(255, 255, 255)"}
TRANSPARENT = "rgba(0,0,0,0)"


@functools.cache
def _dark_template() -> dict:
    import plotly.io as pio
    from plotly.utils import PlotlyJSONEncoder

    return json.loads(
        json.dumps(pio.templates["plotly_dark"].to_plotly_json(), cls=PlotlyJSONEncoder)
    )


def _is_light(template: object) -> bool:
    if template is None:
        return True
    if isinstance(template, str):
        return "dark" not in template
    if isinstance(template, dict):
        return (template.get("layout") or {}).get("paper_bgcolor") in LIGHT
    return False


def dark(element: Element) -> Element:
    """Return a figure for the dark scheme: a light template (plotly's default, a white one, none) replaced by ``plotly_dark``, its backgrounds transparent unless the figure sets its own; a dark template stays."""
    figure = dict(element.get("data") or {})
    layout = dict(figure.get("layout") or {})
    if not _is_light(layout.get("template")):
        return element
    layout["template"] = _dark_template()
    for key in ("paper_bgcolor", "plot_bgcolor"):
        layout.setdefault(key, TRANSPARENT)
    figure["layout"] = layout
    return {**element, "data": figure}


def _figure(element: Element, id_: dict) -> object:
    figure = dict(element["data"])
    layout = dict(figure.get("layout") or {})
    # zoom and selections survive a redraw of the same tile
    layout.setdefault("uirevision", id_["node"])
    figure["layout"] = layout
    return dcc.Graph(
        figure=figure,
        id=id_,
        config={"displaylogo": False},
        style={"height": "100%", "minHeight": "220px"},
    )


def _table(element: Element, id_: dict) -> object:
    data = element["data"]
    head = html.Thead(html.Tr([html.Th(str(c)) for c in data["columns"]]))
    body = html.Tbody(
        [html.Tr([html.Td(_cell(v)) for v in row]) for row in data["rows"]]
    )
    return html.Table(
        [head, body],
        id=id_,
        className="ck-table",
        style={"borderCollapse": "collapse", "width": "100%"},
    )


def _cell(value: object) -> str:
    if isinstance(value, float):
        return f"{value:.4g}"
    return "" if value is None else str(value)


def _text(element: Element, id_: dict) -> object:
    return html.P(str(element["data"]), id=id_)


#: The style of a note's folded error: the traceback in a small monospace box that scrolls.
DETAIL_STYLE = {
    "fontFamily": "var(--mantine-font-family-monospace, monospace)",
    "fontSize": "0.8em",
    "whiteSpace": "pre",
    "overflow": "auto",
    "maxHeight": "320px",
    "margin": "4px 0 0",
    "padding": "8px",
    "borderRadius": "4px",
    "background": "var(--mantine-color-default-hover, #f1f3f5)",
    "color": "var(--mantine-color-text, inherit)",
}


def _note(element: Element, id_: dict) -> object:
    text = html.P(str(element["data"]), id=id_, className="ck-note", style=NOTE_STYLE)
    detail = element.get("detail")
    if not isinstance(detail, str) or not detail:
        return text
    # the error folded under the note, as a browser's own disclosure (no callback)
    folded = html.Details(
        [
            html.Summary("Show error", style={"cursor": "pointer"}),
            html.Div(
                [
                    dcc.Clipboard(
                        content=detail,
                        title="Copy error",
                        style={"position": "absolute", "top": "8px", "right": "8px"},
                    ),
                    html.Pre(detail, style=DETAIL_STYLE),
                ],
                style={"position": "relative"},
            ),
        ],
        className="ck-error",
        style={**NOTE_STYLE, "marginTop": 0},
    )
    return html.Div([text, folded])


def _columns(element: Element, id_: dict) -> object:
    raise NotImplementedError(
        "drawn by render, which passes the renderers on"
    )  # a placeholder a project kind may replace


def _stack(element: Element, id_: dict) -> object:
    raise NotImplementedError("drawn by render, which passes the renderers on")


#: The component of each kind of element: ``(element, id) -> component``. The
#: containers' entries are placeholders: ``render`` draws them. Read-only: a project's
#: kinds go through ``with_kinds``.
RENDERERS: Mapping[str, Callable[[Element, dict], object]] = types.MappingProxyType(
    {
        "figure": _figure,
        "table": _table,
        "text": _text,
        "note": _note,
        "columns": _columns,
        "stack": _stack,
    }
)
#: The gap between the parts of a container.
GAP = "12px"


def _container(
    element: Element,
    id_: dict,
    renderers: Mapping[str, Callable],
    depth: int,
    theme: str | None = None,
    taken: set | None = None,
    details: bool = False,
    info: Callable[[str], Component] | None = None,
) -> object:
    """Return a container's parts side by side (``columns``, in proportion to its ``widths``) or one under the other (``stack``), each drawn by ``render``."""
    data, kind = element.get("data"), element["kind"]
    if not isinstance(data, list) or not all(isinstance(part, list) for part in data):
        raise ValueError(f"a {kind} element's data is not a list of lists")
    parts = []
    for i, items in enumerate(data):
        drawn = [
            render(
                e,
                id_["node"],
                j,
                renderers=renderers,
                depth=depth + 1,
                prefix=f"{id_['key']}.{i}.",
                theme=theme,
                taken=taken,
                details=details,
                info=info,
            )
            for j, e in enumerate(items)
        ]
        parts.append(
            html.Div(
                drawn,
                className="ck-column" if kind == "columns" else "ck-row",
                style={"minWidth": 0},
            )
        )
    if kind == "stack":
        return html.Div(
            parts,
            id=id_,
            className="ck-stack",
            style={"display": "flex", "flexDirection": "column", "gap": GAP},
        )
    widths = element.get("widths")
    if (
        not isinstance(widths, list)
        or len(widths) != len(parts)
        or not all(
            isinstance(w, int | float) and not isinstance(w, bool) and w > 0
            for w in widths
        )
    ):
        widths = [1] * len(parts)
    columns = " ".join(f"minmax(0, {w:g}fr)" for w in widths)
    return html.Div(
        parts,
        id=id_,
        className="ck-columns",
        style={"display": "grid", "gap": GAP, "gridTemplateColumns": columns},
    )


def _unique(node: str, role: str, key: str, taken: set) -> dict:
    """Return the id of a key in a tile, with a suffix if the tile drew it before; mark it taken."""
    found, n = key, 1
    while (role, found) in taken:
        n += 1
        found = f"{key}~{n}"
    taken.add((role, found))
    return cid(node, role, found)


def with_kinds(
    elements: Mapping[str, Callable] | None,
) -> Mapping[str, Callable[[Element, dict], object]]:
    """Return the renderers with a project's element kinds merged over ``RENDERERS``.

    Raises ``ValueError`` on a kind that is not a string or a renderer that is not
    callable.
    """
    found = dict(elements or {})
    for kind, renderer in found.items():
        if not isinstance(kind, str) or not kind or not callable(renderer):
            raise ValueError(
                f"element kind {kind!r}: a name and a function (element, id) -> component"
            )
    return {**RENDERERS, **found}


def render(
    element: object,
    node: str,
    index: int,
    *,
    renderers: Mapping[str, Callable] = RENDERERS,
    depth: int = 0,
    prefix: str = "",
    theme: str | None = None,
    taken: set | None = None,
    details: bool = False,
    info: Callable[[str], Component] | None = None,
) -> object:
    """Return an element's component with its title, caption and ``info``; a note for an unknown kind or a renderer that fails.

    Parameters
    ----------
    element
        The element to draw.
    node
        The id of the tile's node.
    index
        The element's position in its tile or container; the key of an element without
        an ``id``.
    renderers
        The renderer of each element kind.
    depth
        How deep in containers the element sits; deeper than ``MAX_NESTING``: a note.
    prefix
        Put before the key of an element without an ``id`` (in a container: the
        container's key, the part and a dot), so every element of a tile has its own.
    theme
        The colour scheme: ``"dark"`` gives the kit's figures a dark template
        (``dark``); a project's renderer of ``figure`` gets the element as it is.
    taken
        The ``(role, key)`` pairs already drawn in the tile; a key drawn before gets a
        suffix ``~2``, ``~3``, ..., so no two components share an id. Filled in place.
    details
        If True, a renderer that fails gives its traceback folded under the note.
    info
        The function that draws an element's ``info`` as an (i) in its head, beside
        its title: ``info(text) -> component``. None: the text under the element (as
        in an export).
    """
    if taken is None:
        taken = set()
    if not isinstance(element, dict):
        return _note(
            {
                "kind": "note",
                "data": f"Cannot show an element of kind {type(element).__name__!r}.",
            },
            _unique(node, "el", prefix + str(index), taken),
        )
    kind = element.get("kind")
    # a kind that is no string (a list, say) cannot be looked up
    if not isinstance(kind, str) or kind not in renderers:
        return _note(
            {"kind": "note", "data": f"Cannot show an element of kind {kind!r}."},
            _unique(node, "el", prefix + str(index), taken),
        )
    # a figure's id has the role "el" (its clicks and selections are events); other elements "item"
    role = "el" if kind == "figure" else "item"
    id_ = _unique(
        node,
        role,
        str(element["id"]) if "id" in element else prefix + str(index),
        taken,
    )
    # a container of the kit's (not replaced by a project kind): its parts through the same renderers
    contains = kind in CONTAINERS and renderers.get(kind) is RENDERERS[kind]
    if contains and depth >= MAX_NESTING:
        return _note(
            {
                "kind": "note",
                "data": f"Containers nested deeper than {MAX_NESTING} are not shown.",
            },
            id_,
        )
    try:
        if (
            kind == "figure"
            and theme == "dark"
            and renderers.get(kind) is RENDERERS[kind]
        ):
            element = dark(cast("Element", element))
        component = (
            _container(
                cast("Element", element),
                id_,
                renderers,
                depth,
                theme,
                taken,
                details=details,
                info=info,
            )
            if contains
            else renderers[kind](element, id_)
        )
    except Exception:
        logger.exception(
            "renderer failed: node=%s element=%s kind=%s",
            node,
            id_["key"],
            kind,
        )
        failed: Element = {"kind": "note", "data": "This element could not be drawn."}
        if details:
            failed["detail"] = traceback.format_exc()
        return _note(failed, id_)
    parts = []
    text = element.get("info")
    text = text if isinstance(text, str) and text else None
    title = (
        [
            html.Div(
                str(element["title"]),
                className="ck-title",
                style={"fontWeight": 600, "marginBottom": "4px"},
            )
        ]
        if element.get("title")
        else []
    )
    if text is not None and info is not None:
        # the (i) at the head's right end, beside the title if there is one
        style = {**HEAD_STYLE, **({} if title else {"justifyContent": "flex-end"})}
        parts.append(html.Div([*title, info(text)], className="ck-head", style=style))
    else:
        parts += title
    parts.append(component)
    if element.get("caption"):
        parts.append(
            html.Div(str(element["caption"]), className="ck-caption", style=NOTE_STYLE)
        )
    if text is not None and info is None:
        parts.append(html.Div(text, className="ck-info", style=NOTE_STYLE))
    return html.Div(parts, className=f"ck-element ck-{element['kind']}")


def render_elements(
    elements: list,
    node: str,
    *,
    renderers: Mapping[str, Callable] = RENDERERS,
    theme: str | None = None,
    details: bool = False,
    info: Callable[[str], Component] | None = None,
) -> list:
    """Return the components of a node's elements, in order (``theme``, ``info``: as ``render``'s; ``details``: if True, a note's error is folded under it, else left out)."""
    taken: set = set()
    shown = elements if details else [without_detail(e) for e in elements]
    drawn = [
        render(
            e,
            node,
            i,
            renderers=renderers,
            theme=theme,
            taken=taken,
            details=details,
            info=info,
        )
        for i, e in enumerate(shown)
    ]
    return drawn
