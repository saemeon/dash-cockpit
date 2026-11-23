"""A page as components: the tile frame with its ``⋯`` menu, nested groups as bands, the navbar's group controls."""

import dataclasses
import hashlib
import json
import math
from collections.abc import Collection, Mapping, Sequence

import dash_mantine_components as dmc
from dash import dcc, html

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.controls import Control, sections, visible
from dash_cockpit.core.pages import Page, missing, page_groups, placed, unplaced
from dash_cockpit.core.state import (
    State,
    area,
    children,
    index,
    is_group,
    loose,
    on_page,
    own_controls,
    page_of,
    pages,
    ref_choices,
    reference,
    reference_key,
    resolve,
    shared_key,
    span,
    template,
)
from dash_cockpit.kit.components import control_box
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell.plugins import GridPlugin

TILE_STYLE = {"minHeight": "280px", "display": "flex", "flexDirection": "column"}
#: The least height of a ``"tall"`` tile.
TALL = "560px"
#: The grid's columns by window width (Mantine breakpoints: md 62em, xl 88em).
COLUMNS = {"base": 1, "md": 2, "xl": 3}
#: The window width from which a layout template is drawn; narrower, its tiles stand in
#: one column, in the order of their areas.
TEMPLATE_BREAKPOINT = "62em"
#: The tile width below which a ``columns`` element stands in one column.
COLUMNS_MIN = "480px"
#: The CSS of tile widths: a tile of span 2 takes two columns where the grid has two or
#: more (one column: the whole row), a tile of span "full" the whole row. A layout
#: template: its areas (``--ck-areas``) and columns (``--ck-columns``) from the
#: breakpoint on, each tile in its area (``--ck-area``); below, one column. A frameless
#: tile's menu; a ``columns`` element in one column in a tile narrower than
#: ``COLUMNS_MIN``; nested bands and the kit's Dash core components (their ``--Dash-*``
#: variables) in the dark scheme.
STYLE = """<style>
.ck-span-full { grid-column: 1 / -1; }
@media (min-width: 62em) { .ck-span-2 { grid-column: span 2; } }
.ck-template { display: grid; gap: var(--mantine-spacing-md); grid-template-columns: minmax(0, 1fr); }
@media (min-width: BREAKPOINT) {
  .ck-template { grid-template-areas: var(--ck-areas); grid-template-columns: var(--ck-columns); }
  .ck-template > .ck-area { grid-area: var(--ck-area); }
}
.ck-template + .ck-grid { margin-top: var(--mantine-spacing-md); }
.ck-bare { position: relative; }
.ck-bare > .ck-menu { position: absolute; top: 0; right: 0; z-index: 2; opacity: 0; transition: opacity 0.15s; }
.ck-bare:hover > .ck-menu, .ck-bare:focus-within > .ck-menu { opacity: 1; }
@media (hover: none) { .ck-bare > .ck-menu { opacity: 0.6; } }
.ck-tile { container-type: inline-size; }
.ck-navbar-shell { container-type: inline-size; }
.ck-narrow { display: none; }
@container (max-width: 120px) {
  .ck-wide { display: none; }
  .ck-narrow { display: flex; flex-direction: column; align-items: center; gap: 6px; padding-top: 10px; }
}
.ck-band { background: var(--mantine-color-gray-0); }
[data-mantine-color-scheme="dark"] .ck-band { background: var(--mantine-color-dark-6); }
[data-mantine-color-scheme="dark"] .ck-control > button { background: var(--mantine-color-default); color: var(--mantine-color-text); border: 1px solid var(--mantine-color-default-border); border-radius: 4px; }
:root[data-mantine-color-scheme="dark"] {
  --Dash-Fill-Inverse-Strong: var(--mantine-color-body);
  --Dash-Text-Primary: var(--mantine-color-text);
  --Dash-Text-Strong: var(--mantine-color-text);
  --Dash-Text-Weak: var(--mantine-color-dimmed);
  --Dash-Text-Disabled: var(--mantine-color-dark-3);
  --Dash-Stroke-Strong: var(--mantine-color-dark-3);
  --Dash-Stroke-Weak: var(--mantine-color-dark-4);
  --Dash-Fill-Interactive-Weak: rgba(255, 255, 255, 0.05);
  --Dash-Fill-Primary-Hover: rgba(255, 255, 255, 0.06);
  --Dash-Fill-Primary-Active: rgba(255, 255, 255, 0.1);
  --Dash-Fill-Disabled: rgba(255, 255, 255, 0.08);
  --Dash-Shading-Strong: rgba(0, 0, 0, 0.6);
  --Dash-Shading-Weak: rgba(0, 0, 0, 0.4);
}
@container (max-width: COLUMNS_MIN) { .ck-columns { grid-template-columns: minmax(0, 1fr) !important; } }
</style>""".replace("BREAKPOINT", TEMPLATE_BREAKPOINT).replace(
    "COLUMNS_MIN", COLUMNS_MIN
)
#: The step of a tile's measured width in pixels: a tile is re-run when its width
#: crosses a step, not on every pixel.
WIDTH_STEP = 50
#: How long a tile's width stays still before it is sent (ms); a tile's first measure
#: is sent at once.
WIDTH_DELAY = 150
#: In the browser: each tile's inner width (``.ck-tile``, its id's ``node``), in steps of
#: ``WIDTH_STEP``, into the store ``ck-width`` (node -> pixels), only when a step changes;
#: a tile not laid out yet (width 0) is not measured. Installed once, before Dash; tiles
#: are found as they are added to the page. ``window.dashCockpitWidths()`` measures every
#: tile now and returns the widths (the callback ``measure`` after each page draw).
WIDTH_SCRIPT = """<script>
(function () {
  const STEP = WIDTH_STEP, DELAY = WIDTH_DELAY;
  const widths = {}, pending = new Map();
  let timer = null;
  function node(el) { try { return JSON.parse(el.id).node; } catch (e) { return null; } }
  function keep(id, px) {
    if (!(px > 0)) { return false; }
    const step = Math.round(px / STEP) * STEP;
    if (widths[id] === step) { return false; }
    widths[id] = step;
    return true;
  }
  function inner(el) {
    const cs = getComputedStyle(el);
    return el.clientWidth - parseFloat(cs.paddingLeft || 0) - parseFloat(cs.paddingRight || 0);
  }
  window.dashCockpitWidths = function () {
    document.querySelectorAll(".ck-tile").forEach(function (el) {
      const id = node(el);
      if (id !== null) { keep(id, inner(el)); }
    });
    return Object.assign({}, widths);
  };
  if (typeof ResizeObserver === "undefined") { return; }
  function flush() {
    timer = null;
    const dc = window.dash_clientside;
    if (!dc || !dc.set_props) { timer = setTimeout(flush, DELAY); return; }
    let changed = false;
    pending.forEach(function (px, id) { changed = keep(id, px) || changed; });
    pending.clear();
    if (changed) { dc.set_props("ck-width", {data: Object.assign({}, widths)}); }
  }
  const sizes = new ResizeObserver(function (entries) {
    let first = false;
    entries.forEach(function (e) {
      const id = node(e.target);
      if (id === null) { return; }
      first = first || !(id in widths);
      pending.set(id, e.contentRect.width);
    });
    clearTimeout(timer);
    if (first) { flush(); } else { timer = setTimeout(flush, DELAY); }
  });
  function each(root, f) {
    if (!(root instanceof Element)) { return; }
    if (root.classList.contains("ck-tile")) { f(root); }
    root.querySelectorAll(".ck-tile").forEach(f);
  }
  new MutationObserver(function (records) {
    records.forEach(function (r) {
      r.removedNodes.forEach(function (n) { each(n, function (el) { sizes.unobserve(el); }); });
      r.addedNodes.forEach(function (n) { each(n, function (el) { sizes.observe(el); }); });
    });
  }).observe(document.documentElement, {childList: true, subtree: true});
})();
</script>""".replace("WIDTH_STEP", str(WIDTH_STEP)).replace(
    "WIDTH_DELAY", str(WIDTH_DELAY)
)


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
    pending = getattr(backends, "pending", None)
    if pending is not None and pending(node.get("backend")):
        return backends.title(node["backend"])  # not loaded for a title
    backend = backends.get(node.get("backend"))
    if backend is None:
        return f"{node.get('backend')} (not available)"
    if is_group(node):
        group = backend.groups.get(node.get("group"))
        return group.label if group else node.get("group", "")
    view = backend.views.get(node.get("view"))
    return view.label if view else f"{node.get('view')} (not available)"


def gear(node_id: str, label: str = "Settings") -> dmc.ActionIcon:
    """Return a node's ``⚙``: a click opens its settings (the drawer, or the docked panel)."""
    return dmc.ActionIcon(
        "⚙",
        id=cid(node_id, "menu", "settings"),
        n_clicks=0,
        variant="subtle",
        color="gray",
        size="sm",
        **{"aria-label": label},
    )


def menu(node_id: str, view: object = None) -> dmc.Menu:
    """Return a tile's ``⋯`` menu: its view's own items (``View.menu``: a link, or an event), then Refresh (runs the tile again), Download and About; its settings open on its ``⚙`` (``gear``)."""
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
    items = [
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
) -> object:
    """Return a tile's frame: title and menu, its ``resolved`` store (filled by the router) and its body (filled by the tile callback); a view without ``chrome``: the menu in a corner and the body.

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
    body = dcc.Loading(
        html.Div(id=cid(node["id"], "body"), style={"height": "100%"}),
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
    # its id and class: the browser measures its width (``WIDTH_SCRIPT``)
    if not chrome:
        bare = html.Div(
            [
                html.Div(
                    dmc.Group([gear(node["id"]), menu(node["id"], view)], gap=2),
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
            dmc.Group([gear(node["id"]), menu(node["id"], view)], gap=2, wrap="nowrap"),
        ],
        justify="space-between",
        wrap="nowrap",
    )
    paper = dmc.Paper(
        [head, store, inner],
        id=cid(node["id"], "tile"), withBorder=True, radius="md", p="sm", className=f"ck-tile {width}", style=style,
    )  # fmt: skip
    return paper


def _view(node: Mapping, backends: Mapping[str, Backend]) -> object:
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
    parts = []
    if view is not None and view.description:
        parts.append(dmc.Text(view.description, size="sm"))
    if view is not None and view.link:
        parts.append(
            dmc.Anchor("Open the source", href=view.link, target="_blank", size="sm")
        )
    if backend is not None:
        source = [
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


def _grid(items: list) -> list:
    return (
        [dmc.SimpleGrid(items, cols=COLUMNS, spacing="md", className="ck-grid")]
        if items
        else []
    )


def spans(state: State, node_ids: list[str], backends: Mapping[str, Backend]) -> list:
    """Return the width of each tile of a page, in order: a change redraws the page."""
    nodes = index(state)
    return [
        span(nodes[i], backends)
        for i in node_ids
        if i in nodes and not is_group(nodes[i])
    ]


def arrangement(
    state: State, node_ids: list[str], backends: Mapping[str, Backend]
) -> list:
    """Return how a page's nodes are placed, in order: each tile's span and area, each group's layout template: a change redraws the page."""
    nodes = index(state)
    found = []
    for node_id in node_ids:
        node = nodes.get(node_id)
        if node is None:
            continue
        if is_group(node):
            chosen = template(node, backends)
            found.append([node_id, chosen[0] if chosen else None])
        else:
            found.append([node_id, span(node, backends), area(node, backends)])
    return found


def _templated(
    rows: tuple[tuple[str, ...], ...],
    tiles: list[Mapping],
    state: State,
    backends: Mapping[str, Backend],
) -> tuple[list, list[Mapping]]:
    """Return a layout template with the tiles placed in their areas (in the order of the areas: the order of one column), and the tiles left over."""
    order = list(dict.fromkeys(c for row in rows for c in row if c != "."))
    placed: dict[str, Mapping] = {}
    rest = []
    for node in tiles:
        name = area(node, backends)
        if name in order and name not in placed:
            placed[name] = node
        else:
            rest.append(node)
    if not placed:
        return [], rest
    areas = " ".join('"' + " ".join(row) + '"' for row in rows)
    style = {
        "--ck-areas": areas,
        "--ck-columns": f"repeat({len(rows[0])}, minmax(0, 1fr))",
    }
    drawn = [
        tile(state, placed[name], backends, placed=name)
        for name in order
        if name in placed
    ]
    return [html.Div(drawn, className="ck-template", style=style)], rest


def group_body(
    state: State,
    group_id: str | None,
    backends: Mapping[str, Backend],
    *,
    extra: list | None = None,
    grid: GridPlugin | None = None,
) -> list:
    """Return a group's tiles, in its layout template (the tiles of no area of it after, in a grid) or in a grid, then its nested groups as bands.

    Parameters
    ----------
    state
        The cockpit state.
    group_id
        The id of the group node; None: the nodes without a parent.
    backends
        The backends, by id.
    extra
        More tiles drawn with the group's own (on the first page, the loose tiles).
    grid
        The layout grid plug-in that draws the tiles, placed first as the template
        says; when it is not available, they are drawn as usual under its note. None:
        no grid.
    """
    tiles = [n for n in [*children(state, group_id), *(extra or [])] if not is_group(n)]
    bands = [band(state, n, backends) for n in children(state, group_id) if is_group(n)]
    chosen = template(index(state).get(group_id or "", {}), backends)
    if grid is not None and tiles:
        areas = {n["id"]: area(n, backends) for n in tiles}
        drawn = grid.draw(
            state,
            [n["id"] for n in tiles],
            backends,
            tile=tile,
            template=chosen[1] if chosen else None,
            areas=areas,
        )
        if drawn is not None:
            return [*drawn, *bands]
        return [
            dmc.Alert(grid.unavailable, color="gray", mb="md"),
            *group_body(state, group_id, backends, extra=extra),
        ]
    placed, tiles = (
        _templated(chosen[1], tiles, state, backends) if chosen else ([], tiles)
    )
    return [*placed, *_grid([tile(state, n, backends) for n in tiles]), *bands]


def band(state: State, node: Mapping, backends: Mapping[str, Backend]) -> dmc.Paper:
    """Return a nested group: a titled band with its own ``⚙``, its tiles and groups inside."""
    head = dmc.Group(
        [dmc.Text(title(node, backends), fw=600), gear(node["id"], "Group settings")],
        gap="xs",
    )
    return dmc.Paper(
        [head, *group_body(state, node["id"], backends)],
        withBorder=True,
        radius="md",
        p="sm",
        mt="md",
        className="ck-band",
    )


def failures(
    state: State, node_ids: list[str], backends: Mapping[str, Backend]
) -> list:
    """Return a note per lazy backend of these nodes that could not be loaded."""
    failure = getattr(backends, "failure", None)
    if failure is None:
        return []
    nodes = index(state)
    found = dict.fromkeys(nodes[i].get("backend") for i in node_ids if i in nodes)
    notes = [
        f"{backends.title(b)}: could not be loaded (see the log)."
        for b in found
        if b in backends and failure(b)
    ]
    return [dmc.Alert(n, color="red", mb="md") for n in notes]


def main(
    state: State,
    page: str | None,
    backends: Mapping[str, Backend],
    *,
    grid: GridPlugin | None = None,
) -> list:
    """Return a page's main area: the page group's tiles and bands; on the first page also the loose tiles; a note per backend that could not be loaded.

    Parameters
    ----------
    state
        The cockpit state.
    page
        The page (a top-level group's id); None: the loose tiles only.
    backends
        The backends, by id.
    grid
        The layout grid plug-in that draws the page group's tiles (``group_body``);
        None: no grid.
    """
    if page is None:
        drawn = _grid([tile(state, n, backends) for n in loose(state)]) or [
            dmc.Text("Nothing to show.", c="dimmed")
        ]
        return [*failures(state, [n["id"] for n in loose(state)], backends), *drawn]
    extra = loose(state) if page == page_of(state, None) else []
    # drawing a page loads its lazy backends: the first visit
    drawn = group_body(state, page, backends, extra=extra, grid=grid)
    return [*failures(state, on_page(state, page), backends), *drawn]


def app_page(
    state: State,
    page: Page,
    pages: list[Page],
    backends: Mapping[str, Backend],
    *,
    grid: GridPlugin | None = None,
    apart: Collection[str] = (),
) -> tuple[list, list, list[str]]:
    """Return an app page (``build(pages=...)``): its main area (the tiles in the areas of its template), its navbar (the controls of every group its tiles sit in, each once, in reading order) and the ids of the nodes it draws.

    A placed node the state lacks is named in a note; on the first page, so are the
    tiles no page places.

    Parameters
    ----------
    state
        The cockpit state.
    page
        The app page to draw.
    pages
        The app's pages.
    backends
        The backends, by id.
    grid
        The layout grid plug-in that draws the tiles, placed first as the template
        says; when it is not available, in the template under its note. None: no grid.
    apart
        Group nodes whose controls are drawn elsewhere (``build(regions=...)``): left out
        of the navbar and of the ids drawn here.
    """
    nodes = index(state)
    tiles = placed(page, state)
    groups = page_groups(state, [n for n, _ in tiles])
    # the groups compared with are edited here too, after the page's own
    groups += [
        g for g in compared(state, [n for n, _ in tiles], backends) if g not in groups
    ]
    groups = [g for g in groups if g not in apart]
    notes = [
        f"{page.label}: no tile {node_id!r} (renamed or dropped by a link)."
        for node_id in missing(page, state)
    ]
    if page.id == pages[0].id and (rest := unplaced(pages, state)):
        notes.append(
            "Not on any page: "
            + ", ".join(title(nodes[n], backends) for n in rest)
            + "."
        )
    drawn = []
    if tiles and grid is not None:
        drawn = (
            grid.draw(
                state,
                [n for n, _ in tiles],
                backends,
                tile=tile,
                template=page.template,
                areas=dict(tiles),
            )
            or []
        )
        notes += [] if drawn else [grid.unavailable]
    if tiles and not drawn:
        rows = page.template
        areas = " ".join('"' + " ".join(row) + '"' for row in rows)
        style = {
            "--ck-areas": areas,
            "--ck-columns": f"repeat({len(rows[0])}, minmax(0, 1fr))",
        }
        drawn = [
            html.Div(
                [tile(state, nodes[n], backends, placed=a) for n, a in tiles],
                className="ck-template",
                style=style,
            )
        ]
    ids = [n for n, _ in tiles]
    main = [
        *failures(state, ids, backends),
        *(dmc.Alert(n, color="gray", mb="md") for n in notes),
        *(drawn or [dmc.Text("Nothing to show.", c="dimmed")]),
    ]
    navbar = [
        part
        for i, group in enumerate(groups)
        for part in ([dmc.Divider(my="sm")] if i else [])
        + controls_panel(state, group, backends)
    ]
    return main, navbar, [*groups, *ids]


def links(
    items: list[tuple[str, str]], current: str | None, *, sidebar: bool = False
) -> list:
    """Return a link to every page (``(id, label)``), the current one marked: badges in a row for the header, or a column of links for the sidebar."""
    if sidebar:
        found = [
            dmc.NavLink(
                label=label,
                href="/" + page_id,
                active=page_id == current,
                refresh=False,
                variant="light",
            )
            for page_id, label in items
        ]
        return [*found, dmc.Divider(my="sm")] if found else []
    return [
        dcc.Link(
            dmc.Badge(
                label,
                variant="filled" if page_id == current else "light",
                style={"cursor": "pointer"},
            ),
            href="/" + page_id,
            refresh=False,
        )
        for page_id, label in items
    ]


def app_nav(pages: list[Page], current: str | None, *, sidebar: bool = False) -> list:
    """Return a link to every app page, the current one marked (``links``)."""
    return links([(p.id, p.label) for p in pages], current, sidebar=sidebar)


def sidebar_groups(
    state: State, node_ids: Sequence[str], backends: Mapping[str, Backend]
) -> tuple[list, list[str]]:
    """Return the controls of the group nodes placed in the sidebar on every page (``build(regions={id: "left"})``), in the order given, with a note per one the state lacks (a link renamed or dropped it), and the ids drawn."""
    nodes = index(state)
    shown = [n for n in node_ids if n in nodes and is_group(nodes[n])]
    parts = [
        part
        for i, node_id in enumerate(shown)
        for part in ([dmc.Divider(my="sm")] if i else [])
        + controls_panel(state, node_id, backends)
    ]
    lost = [n for n in node_ids if n not in shown]
    if lost:
        parts.append(
            dmc.Text(
                "Not in this state: " + ", ".join(lost) + ".",
                c="dimmed",
                size="sm",
            )
        )
    return parts, shown


def with_choices(
    control: Control, state: State, node_id: str, backends: Mapping[str, Backend]
) -> Control:
    """Return a control as drawn at a node: a ``ref`` control with the group nodes it may name as its options (``core.state.ref_choices``), any other as it is."""
    if control.kind != "ref":
        return control
    choices = tuple(
        (n["id"], title(n, backends)) for n in ref_choices(state, node_id, backends)
    )
    return dataclasses.replace(control, options=choices)


def compared(
    state: State, node_ids: list[str], backends: Mapping[str, Backend]
) -> list[str]:
    """Return the group nodes these tiles compare with (their references), each once, in reading order."""
    found = set()
    for node_id in node_ids:
        ref, _ = reference(state, node_id, backends, prepared=False)
        found |= {ref["node"]} if ref else set()
    return [n["id"] for n in state["nodes"] if n["id"] in found]


def section_style(shown: bool) -> dict:
    """Return the style of a section, shown or hidden."""
    return {} if shown else {"display": "none"}


def sectioned(
    node_id: str,
    controls: list[Control],
    drawn: Mapping[str, list],
    *,
    prefix: str = "",
    shown: Mapping[str, bool] | None = None,
) -> list:
    """Return drawn controls grouped by their ``section``: those without one first, then one collapsible section each, in first-seen order (the first open).

    Parameters
    ----------
    node_id
        The id of the node.
    controls
        The controls, in order.
    drawn
        The components of each control, by key.
    prefix
        Put before each section's key (its id's ``key``), to tell apart two sets of
        sections of one node.
    shown
        Whether each control is shown; a section with none shown is drawn hidden. None:
        every section shown.
    """
    found, items = [], []
    for name, members in sections(controls):
        parts = [part for c in members for part in drawn.get(c.key, [])]
        if not name:
            found += parts
            continue
        if not parts:
            continue
        visible_ = shown is None or any(shown.get(c.key, True) for c in members)
        items.append(
            dmc.AccordionItem(
                [dmc.AccordionControl(name), dmc.AccordionPanel(parts)],
                value=prefix + name, id=cid(node_id, "section", prefix + name), style=section_style(visible_),
            )
        )  # fmt: skip
    if items:
        opened = [items[0].value]
        # mounted while folded: the callbacks reach every control
        found.append(
            dmc.Accordion(
                items,
                multiple=True,
                value=opened,
                keepMounted=True,
                variant="contained",
                id=cid(node_id, "sections", prefix),
                persistence=True,
            )
        )
    return found


def controls_panel(
    state: State, node_id: str, backends: Mapping[str, Backend], *, heading: bool = True
) -> list:
    """Return a node's own controls at its values in force (hidden where their ``when`` does not hold; a ``hidden`` control not drawn), by section."""
    node = index(state).get(node_id)
    if node is None:
        return []
    controls = [c for c in own_controls(node, backends) if not c.hidden]
    values, _ = resolve(state, node_id, backends)
    shown = visible(controls, values)
    boxes = {
        c.key: [
            control_box(
                with_choices(c, state, node_id, backends),
                node_id,
                values.get(c.key),
                shown=shown[c.key],
            )
        ]
        for c in controls
    }
    head = [dmc.Text(title(node, backends), fw=600, mb="sm")] if heading else []
    if node.get("backend") not in backends:
        return [*head, dmc.Text("Not available.", c="dimmed", size="sm")]
    if not boxes:
        return [*head, dmc.Text("No settings.", c="dimmed", size="sm")]
    return [*head, *sectioned(node_id, controls, boxes, shown=shown)]


def stacked(*parts: list) -> list:
    """Return parts of the navbar one under the other, a divider between two that are not empty."""
    found: list = []
    for part in parts:
        if part:
            found += [dmc.Divider(my="sm"), *part] if found else list(part)
    return found


def page_items(state: State, backends: Mapping[str, Backend]) -> list[tuple[str, str]]:
    """Return ``(id, label)`` of every page without app pages: the top-level groups."""
    return [(node["id"], title(node, backends)) for node in pages(state)]


def nav(
    state: State,
    page: str | None,
    backends: Mapping[str, Backend],
    *,
    sidebar: bool = False,
) -> list:
    """Return a link to every page (the top-level groups), the current one marked (``links``)."""
    return links(page_items(state, backends), page, sidebar=sidebar)


def initials(label: str) -> str:
    """Return a page's icon in the sidebar's rail: the first letters of its first two words, or of one word its first two letters ("Board" and "Baseline" stay apart)."""
    words = [w for w in label.split() if w[:1].isalnum()]
    if len(words) == 1:
        return words[0][:2].title()
    return "".join(w[0] for w in words[:2]).upper() or "·"


def rail(items: list[tuple[str, str]], current: str | None) -> list:
    """Return the sidebar's rail (the sidebar collapsed on a large window): an icon per page (``(id, label)``), its name on hover, the current one marked."""
    return [
        dcc.Link(
            dmc.Tooltip(
                dmc.ActionIcon(
                    initials(label),
                    variant="filled" if page_id == current else "subtle",
                    color="gray" if page_id != current else None,
                    size="lg",
                    **{"aria-label": label},
                ),
                label=label,
                position="right",
            ),
            href="/" + page_id,
            refresh=False,
        )
        for page_id, label in items
    ]
