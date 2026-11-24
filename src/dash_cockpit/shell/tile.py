"""A tile: its frame (title, (i), settings, ``⋯`` menu), its ``resolved`` store and body, its title and its "About"; ``info_button``, the shell's (i) popover."""

import hashlib
import json
import math
from collections.abc import Mapping

import dash_mantine_components as dmc
from dash import dcc, html
from dash.development.base_component import Component

from dash_cockpit.core.backend import Backend, View
from dash_cockpit.core.state import (
    State,
    index,
    is_group,
    reference_key,
    resolve,
    shared_key,
    span,
)
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell.backends import Backends

TILE_STYLE = {"minHeight": "280px", "display": "flex", "flexDirection": "column"}

#: The least height of a ``"tall"`` tile.
TALL = "560px"

#: The step of a tile's measured width in pixels: a tile is re-run when its width
#: crosses a step, not on every pixel.
WIDTH_STEP = 50

#: How long a tile's width stays still before it is sent (ms); a tile's first measure
#: is sent at once.
WIDTH_DELAY = 150


#: The width of the (i) popover in pixels, and its width for a text longer than
#: ``INFO_LONG`` characters; never wider than the window.
INFO_WIDTH = 280

INFO_WIDE = 420

INFO_LONG = 300

#: The most height of the (i) popover's text; a longer text scrolls inside.
INFO_HEIGHT = "min(60vh, 480px)"


def span_class(width: int | str) -> str:
    """Return the class of a tile's width: ``ck-span-1``, ``ck-span-2`` or ``ck-span-full``."""
    return f"ck-span-{width}"


def digest(values: object) -> str:
    """Return a short hash of JSON-plain data."""
    return hashlib.sha256(
        json.dumps(values, sort_keys=True, default=str).encode()
    ).hexdigest()[:16]


def width_step(px: object) -> int | None:
    """Return a measured width in pixels rounded to ``WIDTH_STEP``; None for anything but a positive finite number."""
    if (
        isinstance(px, bool)
        or not isinstance(px, int | float)
        or not math.isfinite(px)
        or px <= 0
    ):
        return None
    # half up, as the browser's Math.round
    return int(math.floor(px / WIDTH_STEP + 0.5) * WIDTH_STEP) or None


def resolved(
    state: State,
    node_id: str,
    backends: Mapping[str, Backend],
    *,
    width_px: int | None = None,
    theme: str | None = None,
) -> dict:
    """Return what a tile's ``resolved`` store holds: its values in force, their notes, its width (``width_px``), the colour scheme (``theme``) and a hash of what its run depends on (with its shared step's group values).

    Parameters
    ----------
    state
        The cockpit state.
    node_id
        The id of the tile.
    backends
        The backends, by id.
    width_px
        The tile's last measured width in pixels; None: not measured.
    theme
        The colour scheme in force (None: light); hashed, so a switch re-runs every
        tile.
    """
    values, notes = resolve(state, node_id, backends)
    node = index(state).get(node_id, {})
    backend = backends.get(node.get("backend"))
    version = backend.version if backend else None
    scheme = "dark" if theme == "dark" else "light"
    # the light scheme hashes as before: a page without a switch re-runs nothing
    depends = [
        node.get("backend"),
        version,
        node.get("view"),
        values,
        *([width_px] if width_px is not None else []),
        *([scheme] if scheme == "dark" else []),
    ]
    # the group's values its shared step reads: a tile that owns a key still follows them
    shared = shared_key(state, node_id, backends)
    depends += [list(shared)] if shared is not None else []
    # the reference's values and shared step: a change of the reference group re-runs the tile
    compared = reference_key(state, node_id, backends)
    depends += [["reference", *compared]] if compared is not None else []
    found = {
        "values": values,
        "notes": notes,
        "width_px": width_px,
        "theme": scheme,
        "hash": digest(depends),
    }
    return found


def title(node: Mapping, backends: Mapping[str, Backend]) -> str:
    """Return a node's title: its own, else its group's or view's label."""
    if node.get("title"):
        return node["title"]
    # a lazy backend is not loaded for a title
    if isinstance(backends, Backends) and backends.pending(node.get("backend") or ""):
        return backends.title(node["backend"])
    backend = backends.get(node.get("backend"))
    if backend is None:
        return f"{node.get('backend')} (not available)"
    if is_group(node):
        group = backend.groups.get(node.get("group"))
        return group.label if group else node.get("group", "")
    view = backend.views.get(node.get("view"))
    return view.label if view else f"{node.get('view')} (not available)"


def gear(node_id: str, label: str = "Settings") -> dmc.ActionIcon:
    """Return a node's settings button (a flat sliders icon): a click opens its settings (the drawer, or the docked panel)."""
    return dmc.ActionIcon(
        icon("settings"),
        id=cid(node_id, "menu", "settings"),
        n_clicks=0,
        variant="subtle",
        color="gray",
        size="sm",
        **{"aria-label": label},
    )


def icon(name: str) -> html.Span:
    """Return a flat line icon in the text colour: ``settings`` or ``info`` (CSS masks in ``style.ICONS``)."""
    return html.Span(className=f"ck-ico ck-ico-{name}")


def info_button(text: str) -> dmc.Popover:
    """Return an (i) button that shows a text in a popover: a click opens it, a click elsewhere or Escape closes it; a long text scrolls inside (``INFO_HEIGHT``), in a wider popover (``INFO_WIDE``)."""
    target = dmc.ActionIcon(
        icon("info"),
        variant="subtle",
        color="gray",
        size="sm",
        className="ck-info-button",
        **{"aria-label": "About this"},
    )
    return dmc.Popover(
        [
            dmc.PopoverTarget(target),
            dmc.PopoverDropdown(
                # its own scroll box, focused when the popover opens
                html.Div(
                    dmc.Text(text, size="sm", style={"whiteSpace": "pre-line"}),
                    tabIndex="0",
                    className="ck-info-text",
                    style={"maxHeight": INFO_HEIGHT, "overflowY": "auto"},
                ),
                style={"maxWidth": "calc(100vw - 32px)"},
            ),
        ],
        width=INFO_WIDE if len(text) > INFO_LONG else INFO_WIDTH,
        # opened, the focus goes into the text (the arrow keys scroll it); closed, back
        trapFocus=True,
        returnFocus=True,
        position="bottom-end",
        withArrow=True,
        shadow="md",
    )


def menu(node_id: str, view: object = None) -> dmc.Menu:
    """Return a tile's ``⋯`` menu: Settings (as its settings button, ``gear``), its view's own items (``View.menu``: a link, or an event), then Refresh (runs the tile again), Download and About."""
    own = []
    for entry in getattr(view, "menu", ()):
        if entry.href:
            own.append(dmc.MenuItem(entry.label, href=entry.href, target="_blank"))
        else:
            own.append(
                dmc.MenuItem(
                    entry.label, id=cid(node_id, "custom", entry.id), n_clicks=0
                )
            )
    standard = (
        ("refresh", "Refresh"),
        ("download", "Download"),
        ("about", "About"),
    )
    # the same settings as the tile's button (``gear``); its own id, so no id is drawn twice
    settings = dmc.MenuItem(
        "Settings",
        id=cid(node_id, "menu", "open"),
        n_clicks=0,
        leftSection=icon("settings"),
    )
    items = [
        settings,
        dmc.MenuDivider(),
        *own,
        *([dmc.MenuDivider()] if own else []),
        *(
            dmc.MenuItem(label, id=cid(node_id, "menu", key), n_clicks=0)
            for key, label in standard
        ),
    ]
    target = dmc.ActionIcon(
        "⋯", variant="subtle", color="gray", size="sm", **{"aria-label": "Menu"}
    )
    return dmc.Menu(
        [dmc.MenuTarget(target), dmc.MenuDropdown(items)],
        position="bottom-end",
        shadow="md",
    )


def tile(
    state: State,
    node: Mapping,
    backends: Mapping[str, Backend],
    *,
    placed: str | None = None,
) -> Component:
    """Return a tile's frame: title, (i) (its view's description, if any) and menu, its ``resolved`` store (filled by the router) and its body (filled by the tile callback); a view without ``chrome``: the menu in a corner and the body.

    Parameters
    ----------
    state
        The cockpit state.
    node
        The tile's node.
    backends
        The backends, by id.
    placed
        The area of a layout template it is placed in; None: a cell of the grid of
        spans.
    """
    view = _view(node, backends)
    chrome = view.chrome if view is not None else True
    # empty: the router fills it, which runs the tile (a store drawn full would not trigger it)
    store = dcc.Store(id=cid(node["id"], "resolved"))
    # a view that refreshes itself: a timer per tile, none for the others
    if view is not None and view.refresh:
        store = html.Div(
            [
                store,
                dcc.Interval(
                    id=cid(node["id"], "interval"),
                    interval=view.refresh * 1000,
                    n_intervals=0,
                ),
            ]
        )
    # the tile callbacks answer into ``result``; the browser shows it in the body while
    # its hash is current (``clientside.SHOW``); inside the Loading, which spins meanwhile
    body = dcc.Loading(
        [
            html.Div(id=cid(node["id"], "body"), style={"height": "100%"}),
            dcc.Store(id=cid(node["id"], "result")),
        ],
        type="dot",
        delay_show=300,
    )
    width = span_class(span(node, backends)) if placed is None else "ck-area"
    style = tile_style(view.height if view is not None else "auto", chrome=chrome)
    style.update({"--ck-area": placed} if placed is not None else {})
    scroll = (
        {"overflow": "auto", "minHeight": 0}
        if isinstance(style.get("height"), str)
        else {}
    )
    inner = html.Div(body, style={"flex": 1, **scroll})
    # the view's description in an (i), beside the settings and the menu
    told = (
        [info_button(view.description)] if view is not None and view.description else []
    )
    # its id and class: the browser measures its width (``WIDTH_SCRIPT``)
    if not chrome:
        bare = html.Div(
            [
                html.Div(
                    dmc.Group([*told, gear(node["id"]), menu(node["id"], view)], gap=2),
                    className="ck-menu",
                ),
                store,
                inner,
            ],
            id=cid(node["id"], "tile"),
            className=f"ck-tile ck-bare {width}",
            style=style,
        )
        return bare
    head = dmc.Group(
        [
            dmc.Text(title(node, backends), fw=600, size="sm"),
            dmc.Group(
                [*told, gear(node["id"]), menu(node["id"], view)], gap=2, wrap="nowrap"
            ),
        ],
        justify="space-between",
        wrap="nowrap",
    )
    paper = dmc.Paper(
        [head, store, inner],
        id=cid(node["id"], "tile"), withBorder=True, radius="md", p="sm", className=f"ck-tile {width}", style=style,
    )  # fmt: skip
    return paper


def _view(node: Mapping, backends: Mapping[str, Backend]) -> View | None:
    backend = backends.get(node.get("backend"))
    return (
        backend.views.get(node.get("view"))
        if backend is not None and not is_group(node)
        else None
    )


def about(node: Mapping, backends: Mapping[str, Backend]) -> list:
    """Return the "About" dialog's content for a tile: its view's description and link, its backend's title, description and link."""
    backend = backends.get(node.get("backend"))
    view = _view(node, backends)
    parts: list = []
    if view is not None and view.description:
        parts.append(dmc.Text(view.description, size="sm"))
    if view is not None and view.link:
        parts.append(
            dmc.Anchor("Open the source", href=view.link, target="_blank", size="sm")
        )
    if backend is not None:
        source: list = [
            dmc.Text(["From ", html.Strong(backend.title)], size="sm", c="dimmed")
        ]
        source += (
            [dmc.Text(backend.description, size="sm", c="dimmed")]
            if backend.description
            else []
        )
        source += (
            [
                dmc.Anchor(
                    f"Open {backend.title}",
                    href=backend.link,
                    target="_blank",
                    size="sm",
                )
            ]
            if backend.link
            else []
        )
        parts += [dmc.Divider(my=4), *source] if parts else source
    return [
        dmc.Stack(
            parts or [dmc.Text("Nothing more to say.", c="dimmed", size="sm")], gap="xs"
        )
    ]


def tile_style(height: int | str, *, chrome: bool = True) -> dict:
    """Return the style of a tile's frame of a height (``View.height``): ``auto`` at least 280 px with its frame (its content's without), ``tall`` at least ``TALL``, pixels fixed."""
    if isinstance(height, int) and not isinstance(height, bool):
        return {**TILE_STYLE, "minHeight": 0, "height": f"{height}px"}
    if height == "tall":
        return {**TILE_STYLE, "minHeight": TALL}
    return dict(TILE_STYLE) if chrome else {**TILE_STYLE, "minHeight": 0}
