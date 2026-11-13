"""A page as components: the tile frame with its ``⋯`` menu, nested groups as bands, the navbar's group controls."""

import hashlib
import json
from collections.abc import Mapping

import dash_mantine_components as dmc
from dash import dcc, html

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.controls import Control, sections, visible
from dash_cockpit.core.state import (
    State,
    children,
    index,
    is_group,
    own_controls,
    pages,
    resolve,
)
from dash_cockpit.kit.components import control_box
from dash_cockpit.kit.ids import cid

TILE_STYLE = {"minHeight": "280px", "display": "flex", "flexDirection": "column"}


def page_of(state: State, pathname: str | None) -> str | None:
    """Return the page a path shows: ``/<page id>``, else the first page (None: the state has no group)."""
    found = [p["id"] for p in pages(state)]
    wanted = (pathname or "").strip("/")
    if wanted in found:
        return wanted
    return found[0] if found else None


def loose(state: State) -> list[dict]:
    """Return the tiles that sit in no group (no parent, or a parent that is not a group node): they show on the first page."""
    nodes = index(state)
    return [n for n in state["nodes"] if not is_group(n) and not is_group(nodes.get(n.get("parent") or "", {"view": ""}))]


def on_page(state: State, page: str | None) -> list[str]:
    """Return the ids of the nodes a page draws, in reading order: the page group, its descendants, and on the first page the loose tiles."""
    found, todo = [], [page] if page else []
    while todo:
        node_id = todo.pop(0)
        found.append(node_id)
        todo += [n["id"] for n in children(state, node_id)]
    first = page_of(state, None)
    if page == first:
        found += [n["id"] for n in loose(state)]
    order = {n["id"]: i for i, n in enumerate(state["nodes"])}
    return sorted(set(found), key=order.get)


def digest(values: object) -> str:
    """Return a short hash of JSON-plain data."""
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()[:16]


def resolved(state: State, node_id: str, backends: Mapping[str, Backend]) -> dict:
    """Return what a tile's ``resolved`` store holds: its values in force, their notes and a hash of what its run depends on."""
    values, notes = resolve(state, node_id, backends)
    node = index(state).get(node_id, {})
    backend = backends.get(node.get("backend"))
    version = backend.version if backend else None
    return {"values": values, "notes": notes, "hash": digest([node.get("backend"), version, node.get("view"), values])}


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


def menu(node_id: str, *, download: bool = True) -> dmc.Menu:
    """Return a node's ``⋯`` menu: Settings, and Download for a tile."""
    items = [dmc.MenuItem("Settings", id=cid(node_id, "menu", "settings"), n_clicks=0)]
    if download:
        items.append(dmc.MenuItem("Download", id=cid(node_id, "menu", "download"), n_clicks=0))
    target = dmc.ActionIcon("⋯", variant="subtle", color="gray", size="sm", **{"aria-label": "Menu"})
    return dmc.Menu([dmc.MenuTarget(target), dmc.MenuDropdown(items)], position="bottom-end", shadow="md")


def tile(state: State, node: Mapping, backends: Mapping[str, Backend]) -> dmc.Paper:
    """Return a tile's frame: title and menu, its ``resolved`` store (filled by the router) and its body (filled by the tile callback)."""
    head = dmc.Group([dmc.Text(title(node, backends), fw=600, size="sm"), menu(node["id"])], justify="space-between", wrap="nowrap")
    # empty: the router fills it, which runs the tile (a store drawn full would not trigger it)
    store = dcc.Store(id=cid(node["id"], "resolved"))
    body = dcc.Loading(html.Div(id=cid(node["id"], "body"), style={"height": "100%"}), type="dot", delay_show=300)
    return dmc.Paper([head, store, html.Div(body, style={"flex": 1})], withBorder=True, radius="md", p="sm", className="ck-tile", style=TILE_STYLE)


def _grid(items: list) -> list:
    return [dmc.SimpleGrid(items, cols={"base": 1, "md": 2, "xl": 3}, spacing="md")] if items else []


def group_body(state: State, group_id: str | None, backends: Mapping[str, Backend], *, extra: list | None = None) -> list:
    """Return a group's tiles in a grid, then its nested groups as bands."""
    tiles = [tile(state, n, backends) for n in [*children(state, group_id), *(extra or [])] if not is_group(n)]
    bands = [band(state, n, backends) for n in children(state, group_id) if is_group(n)]
    return [*_grid(tiles), *bands]


def band(state: State, node: Mapping, backends: Mapping[str, Backend]) -> dmc.Paper:
    """Return a nested group: a titled band with its own ``⚙``, its tiles and groups inside."""
    gear = dmc.ActionIcon("⚙", id=cid(node["id"], "menu", "settings"), n_clicks=0, variant="subtle", color="gray", size="sm", **{"aria-label": "Group settings"})
    head = dmc.Group([dmc.Text(title(node, backends), fw=600), gear], gap="xs")
    return dmc.Paper([head, *group_body(state, node["id"], backends)], withBorder=True, radius="md", p="sm", mt="md", bg="var(--mantine-color-gray-0)")


def failures(state: State, node_ids: list[str], backends: Mapping[str, Backend]) -> list:
    """Return a note per lazy backend of these nodes that could not be loaded."""
    failure = getattr(backends, "failure", None)
    if failure is None:
        return []
    nodes = index(state)
    found = dict.fromkeys(nodes[i].get("backend") for i in node_ids if i in nodes)
    notes = [f"{backends.title(b)}: could not be loaded (see the log)." for b in found if b in backends and failure(b)]
    return [dmc.Alert(n, color="red", mb="md") for n in notes]


def main(state: State, page: str | None, backends: Mapping[str, Backend]) -> list:
    """Return a page's main area: the page group's tiles and bands; on the first page also the loose tiles; a note per backend that could not be loaded."""
    if page is None:
        drawn = _grid([tile(state, n, backends) for n in loose(state)]) or [dmc.Text("Nothing to show.", c="dimmed")]
        return [*failures(state, [n["id"] for n in loose(state)], backends), *drawn]
    extra = loose(state) if page == page_of(state, None) else []
    # drawing a page loads its lazy backends: the first visit
    drawn = group_body(state, page, backends, extra=extra)
    return [*failures(state, on_page(state, page), backends), *drawn]


def section_style(shown: bool) -> dict:
    """Return the style of a section, shown or hidden."""
    return {} if shown else {"display": "none"}


def sectioned(node_id: str, controls: list[Control], drawn: Mapping[str, list], *, prefix: str = "", shown: Mapping[str, bool] | None = None) -> list:
    """Return drawn controls grouped by their ``section``: those without one first, then one collapsible section each, in first-seen order (the first open).

    Parameters
    ----------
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
            )  # fmt: skip
        )
    if items:
        opened = [items[0].value]
        # mounted while folded: the callbacks reach every control
        found.append(dmc.Accordion(items, multiple=True, value=opened, keepMounted=True, variant="contained", id=cid(node_id, "sections", prefix), persistence=True))
    return found


def controls_panel(state: State, node_id: str, backends: Mapping[str, Backend], *, heading: bool = True) -> list:
    """Return a node's own controls at its values in force (hidden where their ``when`` does not hold), by section."""
    node = index(state).get(node_id)
    if node is None:
        return []
    controls = own_controls(node, backends)
    values, _ = resolve(state, node_id, backends)
    shown = visible(controls, values)
    boxes = {c.key: [control_box(c, node_id, values.get(c.key), shown=shown[c.key])] for c in controls}
    head = [dmc.Text(title(node, backends), fw=600, mb="sm")] if heading else []
    if node.get("backend") not in backends:
        return [*head, dmc.Text("Not available.", c="dimmed", size="sm")]
    if not boxes:
        return [*head, dmc.Text("No settings.", c="dimmed", size="sm")]
    return [*head, *sectioned(node_id, controls, boxes, shown=shown)]


def nav(state: State, page: str | None, backends: Mapping[str, Backend]) -> list:
    """Return a link to every page, the current one marked."""
    links = []
    for node in pages(state):
        href = "/" + node["id"]
        label = title(node, backends)
        links.append(dcc.Link(dmc.Badge(label, variant="filled" if node["id"] == page else "light", style={"cursor": "pointer"}), href=href, refresh=False))
    return links
