"""A page's main area: tiles in a layout template or a grid of spans, nested groups as bands, an app page's areas, and the one fallback when the layout grid cannot draw a page."""

from collections.abc import Collection, Mapping, Sequence

import dash_mantine_components as dmc
from dash import html

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.pages import Page, missing, page_groups, placed, unplaced
from dash_cockpit.core.state import (
    State,
    area,
    children,
    index,
    is_group,
    loose,
    on_page,
    page_of,
    reference,
    span,
    template,
)
from dash_cockpit.shell.backends import Backends
from dash_cockpit.shell.panels import controls_panel, layout_choice
from dash_cockpit.shell.plugins import GridPlugin
from dash_cockpit.shell.tile import gear, tile, title

#: The grid's columns by window width (Mantine breakpoints: md 62em, xl 88em).
COLUMNS = {"base": 1, "md": 2, "xl": 3}

#: The window width from which a layout template is drawn; narrower, its tiles stand in
#: one column, in the order of their areas.
TEMPLATE_BREAKPOINT = "62em"


def _grid(items: list) -> list:
    return (
        [dmc.SimpleGrid(items, cols=COLUMNS, spacing="md", className="ck-grid")]
        if items
        else []
    )


def template_style(rows: Sequence[Sequence[str]]) -> dict:
    """Return the style of a ``.ck-template`` grid of a layout template: its areas and columns (CSS variables, ``shell.style.STYLE``)."""
    areas = " ".join('"' + " ".join(row) + '"' for row in rows)
    return {
        "--ck-areas": areas,
        "--ck-columns": f"repeat({len(rows[0])}, minmax(0, 1fr))",
    }


def note(text: str) -> dmc.Alert:
    """Return a note above a page's tiles."""
    return dmc.Alert(text, color="gray", mb="md")


def in_grid(
    grid: GridPlugin | None,
    state: State,
    tiles: Sequence[tuple[str, str | None]],
    backends: Mapping[str, Backend],
    *,
    template: Sequence[Sequence[str]] | None,
) -> tuple[list, list[str]]:
    """Return a page's tiles drawn by the layout grid, and notes: the one place that decides between the grid and the usual layout.

    Without a grid or tiles, nothing and no note; when the plug-in cannot draw (no
    dash-snap-grid), nothing and its note: the caller then draws the tiles as usual
    under the note.

    Parameters
    ----------
    grid
        The layout grid plug-in, if it draws this page; None: not.
    state
        The cockpit state.
    tiles
        ``(node id, area)`` of the page's tiles, in reading order; area None: none.
    backends
        The backends, by id.
    template
        The page's layout template: the tiles' first places.
    """
    if grid is None or not tiles:
        return [], []
    drawn = grid.draw(
        state,
        [n for n, _ in tiles],
        backends,
        tile=tile,
        template=template,
        areas={n: a for n, a in tiles if a is not None},
    )
    if drawn is None:
        return [], [grid.unavailable]
    return drawn, []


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
    drawn = [
        tile(state, placed[name], backends, placed=name)
        for name in order
        if name in placed
    ]
    return [html.Div(drawn, className="ck-template", style=template_style(rows))], rest


def group_body(
    state: State,
    group_id: str | None,
    backends: Mapping[str, Backend],
    *,
    extra: list | None = None,
    grid: GridPlugin | None = None,
    seen: frozenset[str] = frozenset(),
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
    seen
        The groups drawn around this one: a nested group among them (a cycle of
        parents) is not drawn again.
    """
    seen = seen | {group_id} if group_id else seen
    tiles = [n for n in [*children(state, group_id), *(extra or [])] if not is_group(n)]
    bands = [
        band(state, n, backends, seen=seen)
        for n in children(state, group_id)
        if is_group(n) and n["id"] not in seen
    ]
    chosen = template(index(state).get(group_id or "", {}), backends)
    drawn, notes = in_grid(
        grid,
        state,
        [(n["id"], area(n, backends)) for n in tiles],
        backends,
        template=chosen[1] if chosen else None,
    )
    if drawn:
        return [*drawn, *bands]
    placed, tiles = (
        _templated(chosen[1], tiles, state, backends) if chosen else ([], tiles)
    )
    found = [
        *(note(n) for n in notes),
        *placed,
        *_grid([tile(state, n, backends) for n in tiles]),
        *bands,
    ]
    return found


def band(
    state: State,
    node: Mapping,
    backends: Mapping[str, Backend],
    *,
    seen: frozenset[str] = frozenset(),
) -> dmc.Paper:
    """Return a nested group: a titled band with its own settings button, its tiles and groups inside."""
    head = dmc.Group(
        [dmc.Text(title(node, backends), fw=600), gear(node["id"], "Group settings")],
        gap="xs",
    )
    return dmc.Paper(
        [head, *group_body(state, node["id"], backends, seen=seen)],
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
    if not isinstance(backends, Backends):
        return []
    nodes = index(state)
    found = dict.fromkeys(nodes[i].get("backend") for i in node_ids if i in nodes)
    notes = [
        f"{backends.title(b)}: could not be loaded (see the log)."
        for b in found
        if b in backends and backends.failure(b)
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
    groups = app_groups(state, page, backends, apart=apart)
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
    drawn, more = in_grid(grid, state, tiles, backends, template=page.template)
    notes += more
    if tiles and not drawn:
        drawn = [
            html.Div(
                [tile(state, nodes[n], backends, placed=a) for n, a in tiles],
                className="ck-template",
                style=template_style(page.template),
            )
        ]
    ids = [n for n, _ in tiles]
    main = [
        *failures(state, ids, backends),
        *(note(n) for n in notes),
        *(drawn or [dmc.Text("Nothing to show.", c="dimmed")]),
    ]
    navbar = [
        part
        for i, group in enumerate(groups)
        for part in ([dmc.Divider(my="sm")] if i else [])
        + controls_panel(state, group, backends)
    ]
    return main, navbar, [*groups, *ids]


def app_groups(
    state: State,
    page: Page,
    backends: Mapping[str, Backend],
    *,
    apart: Collection[str] = (),
) -> list[str]:
    """Return the group nodes whose controls an app page shows: those its tiles sit in, then those they compare with, each once, in reading order, without ``apart``."""
    tiles = [n for n, _ in placed(page, state)]
    groups = page_groups(state, tiles)
    # the groups compared with are edited here too, after the page's own
    groups += [g for g in compared(state, tiles, backends) if g not in groups]
    found = [g for g in groups if g not in apart]
    return found


def nodes(
    state: State,
    page: Page | None,
    backends: Mapping[str, Backend],
    *,
    apart: Collection[str] = (),
) -> list[str]:
    """Return the ids of the nodes a page draws, in reading order: an app page's groups (without ``apart``) and tiles; a group page's group, its descendants and, on the first page, the loose tiles; no page: the loose tiles."""
    if page is None:
        return on_page(state, None)
    if page.group is not None:
        return on_page(state, page.group)
    found = [*app_groups(state, page, backends, apart=apart)]
    found += [n for n, _ in placed(page, state)]
    return found


def draw(
    state: State,
    page: Page | None,
    pages: Sequence[Page],
    backends: Mapping[str, Backend],
    *,
    grid: GridPlugin | None = None,
    apart: Collection[str] = (),
) -> tuple[list, list]:
    """Return a page's main area and its navbar: an app page's (``app_page``), or a group page's (``main``; the navbar its group's choice of layout template and controls, unless drawn elsewhere); no page: the loose tiles, no navbar.

    Parameters
    ----------
    state
        The cockpit state.
    page
        The page to draw (``shell.context.Cockpit.page``).
    pages
        The app's pages, in order.
    backends
        The backends, by id.
    grid
        The layout grid plug-in, if it draws this page; None: not.
    apart
        Group nodes whose controls are drawn elsewhere (``build(regions=...)``).
    """
    if page is None or page.group is not None:
        group = page.group if page is not None else None
        # the page group's controls, after its choice of layout template (several declared)
        navbar = (
            [
                *layout_choice(state, group, backends),
                *controls_panel(state, group, backends),
            ]
            if group and group not in apart
            else []
        )
        return main(state, group, backends, grid=grid), navbar
    found, navbar, _ = app_page(
        state, page, list(pages), backends, grid=grid, apart=apart
    )
    return found, navbar


def compared(
    state: State, node_ids: list[str], backends: Mapping[str, Backend]
) -> list[str]:
    """Return the group nodes these tiles compare with (their references), each once, in reading order."""
    found = set()
    for node_id in node_ids:
        ref, _ = reference(state, node_id, backends, prepared=False)
        found |= {ref["node"]} if ref else set()
    return [n["id"] for n in state["nodes"] if n["id"] in found]
