"""A node's settings: its controls by section, the "Own" switches of inherited keys, the choice of layout template, and where they show (the drawer, or docked in the AppShell's aside, collapsed to a rail)."""

import dataclasses
from collections.abc import Collection, Mapping, Sequence

import dash_mantine_components as dmc
from dash import html, no_update

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.controls import Control, sections, visible
from dash_cockpit.core.state import (
    State,
    folded_sections,
    index,
    inherited,
    is_group,
    own_controls,
    ref_choices,
    resolve,
    template,
)
from dash_cockpit.kit.components import control_box
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell.nav import NAVBAR_BREAKPOINT
from dash_cockpit.shell.tile import info_button, title

#: The docked settings' width in pixels (the AppShell's aside), and the width of the
#: rail they collapse to.
ASIDE_WIDTH = 360

RAIL_WIDTH = 44

#: The bottom panel's height in pixels (the AppShell's footer, ``build(regions={id:
#: "bottom"})``).
BOTTOM_HEIGHT = 220

#: The style of a part shown, and of one hidden.
SHOWN: dict = {}

HIDDEN = {"display": "none"}


def aside(opened: bool, *, rail: bool = False) -> dmc.AppShell.Aside:
    """Return the AppShell's ``aside``: the docked settings open, collapsed to a rail (``rail``, large windows only), or collapsed."""
    return {
        "width": ASIDE_WIDTH if opened or not rail else RAIL_WIDTH,
        "breakpoint": NAVBAR_BREAKPOINT,
        "collapsed": {"mobile": not opened, "desktop": not (opened or rail)},
    }


def aside_regions(opened: bool) -> dmc.AppShell.Aside:
    """Return the AppShell's ``aside`` that holds the right region's groups and no settings: open or a rail on a large window, collapsed on a small one."""
    return {
        "width": ASIDE_WIDTH if opened else RAIL_WIDTH,
        "breakpoint": NAVBAR_BREAKPOINT,
        "collapsed": {"mobile": True, "desktop": False},
    }


def is_open(
    drawer: bool | None, docked: Mapping | None, style: Mapping | None = None
) -> bool:
    """Return whether a node's settings are showing: the drawer opened, or the aside open (not collapsed, not a rail) with its settings panel shown (``style``)."""
    docked = docked or {}
    collapsed = (docked.get("collapsed") or {}).get("desktop", True)
    shown = style != HIDDEN
    return bool(drawer) or (
        not collapsed and docked.get("width") == ASIDE_WIDTH and shown
    )


def panel(
    place: str | None, title: object, body: object, *, keep: bool = False
) -> tuple:
    """Return a node's settings shown where the viewer chose (``ck-place``): the drawer's ``opened``, ``title`` and body, the aside's title and body, the AppShell's ``aside`` and the styles of the aside's panel and rail; the other place emptied, so no control is drawn twice.

    With ``keep`` (the aside holds the right region's groups), the drawer leaves the
    aside as it is and hides its settings panel.
    """
    if place == "docked":
        return False, no_update, [], title, body, aside(True), SHOWN, HIDDEN
    if keep:
        return True, title, body, no_update, [], no_update, HIDDEN, no_update
    return True, title, body, no_update, [], aside(False), no_update, no_update


def closed(place: str | None, *, keep: bool = False) -> tuple:
    """Return the settings closed (the outputs of ``panel``): docked, the aside a rail whose settings icon opens them again; in the drawer, the aside collapsed.

    With ``keep`` (the aside holds the right region's groups), the aside stays open for
    them, its settings panel hidden.
    """
    if keep:
        docked = place == "docked"
        return (
            False if docked else no_update,
            no_update,
            [] if docked else no_update,
            no_update,
            [],
            aside_regions(True),
            HIDDEN,
            HIDDEN,
        )
    if place == "docked":
        return (
            False,
            no_update,
            [],
            no_update,
            [],
            aside(False, rail=True),
            HIDDEN,
            SHOWN,
        )
    return (
        no_update,
        no_update,
        no_update,
        no_update,
        [],
        aside(False),
        no_update,
        no_update,
    )


def folded() -> tuple:
    """Return the aside that holds the right region's groups folded to a rail, its settings closed (the outputs of ``panel``)."""
    return (
        no_update,
        no_update,
        no_update,
        no_update,
        [],
        aside(False, rail=True),
        HIDDEN,
        SHOWN,
    )


def unfolded() -> tuple:
    """Return the aside that holds the right region's groups open again from its rail, with no settings (the outputs of ``panel``)."""
    return (
        no_update,
        no_update,
        no_update,
        no_update,
        [],
        aside_regions(True),
        HIDDEN,
        HIDDEN,
    )


#: The outputs of ``panel`` and ``closed``.
PANEL = (
    ("ck-drawer", "opened"),
    ("ck-drawer", "title"),
    ("ck-drawer-body", "children"),
    ("ck-aside-title", "children"),
    ("ck-aside-body", "children"),
    ("ck-appshell", "aside"),
    ("ck-aside-panel", "style"),
    ("ck-aside-rail", "style"),
)

#: The prefix of the keys of the inherited controls' sections.
FROM = "from:"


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
    folded: Collection[str] = (),
) -> list:
    """Return drawn controls grouped by their ``section``: those without one first, then one collapsible section each, in first-seen order (the first not ``folded`` open).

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
    folded
        The names of the sections that start folded (``core.state.folded_sections``).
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
        opened = [i.value for i in items if i.value.removeprefix(prefix) not in folded][
            :1
        ]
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
                info=info_button,
            )
        ]
        for c in controls
    }
    head = [dmc.Text(title(node, backends), fw=600, mb="sm")] if heading else []
    if node.get("backend") not in backends:
        return [*head, dmc.Text("Not available.", c="dimmed", size="sm")]
    if not boxes:
        return [*head, dmc.Text("No settings.", c="dimmed", size="sm")]
    folds = folded_sections(state, node_id, backends)
    return [*head, *sectioned(node_id, controls, boxes, shown=shown, folded=folds)]


def settable(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> dict[str, Control]:
    """Return the controls a node may set, by key: its own, and the inherited ones it holds a value of ("Own")."""
    node = index(state).get(node_id)
    if node is None:
        return {}
    found = {c.key: c for c in own_controls(node, backends) if c.kind != "action"}
    held = node.get("values") or {}
    found.update(
        {c.key: c for c in inherited(state, node_id, backends) if c.key in held}
    )
    return found


def body(state: State, node_id: str, backends: Mapping[str, Backend]) -> list:
    """Return the drawer's content for a node: the choice of layout template (a group with several), its own controls, then each inherited control with its "Own" switch (on: the node's own copy, editable)."""
    parts = [
        *layout_choice(state, node_id, backends),
        *controls_panel(state, node_id, backends, heading=False),
    ]
    above = inherited(state, node_id, backends)
    if not above:
        return parts
    node = index(state)[node_id]
    held = node.get("values") or {}
    values, _ = resolve(state, node_id, backends)
    parts.append(dmc.Divider(label="From the group", my="sm"))
    drawn = {}
    for control in above:
        own = control.key in held
        switch = dmc.Switch(
            id=cid(node_id, "own", control.key),
            checked=own,
            label=f"Own: {control.label}",
            size="xs",
            mb=4,
        )
        drawn[control.key] = (
            [
                switch,
                control_box(
                    with_choices(control, state, node_id, backends),
                    node_id,
                    values.get(control.key),
                    info=info_button,
                ),
            ]
            if own
            else [switch]
        )
    folds = folded_sections(state, node_id, backends, above=True)
    return [*parts, *sectioned(node_id, above, drawn, prefix=FROM, folded=folds)]


def has_settings(state: State, node_id: str, backends: Mapping[str, Backend]) -> bool:
    """Return True if a node's settings (``body``) show something: a choice of layout, a control of its own, or an inherited key to own."""
    node = index(state).get(node_id)
    if node is None or node.get("backend") not in backends:
        return False
    found = (
        bool(layout_choice(state, node_id, backends))
        or any(not c.hidden for c in own_controls(node, backends))
        or bool(inherited(state, node_id, backends))
    )
    return found


def layout_choice(state: State, node_id: str, backends: Mapping[str, Backend]) -> list:
    """Return the choice of a group node's layout template, when its group declares several (else nothing)."""
    node = index(state).get(node_id)
    if node is None:
        return []
    backend = backends.get(node.get("backend"))
    group = (
        backend.groups.get(node.get("group"))
        if backend and "view" not in node
        else None
    )
    chosen = template(node, backends)
    if group is None or chosen is None or len(group.layouts) < 2:
        return []
    names = list(group.layouts)
    return [
        dmc.Text("Layout", size="sm", fw=500),
        dmc.SegmentedControl(
            id=cid(node_id, "layout"), data=names, value=chosen[0], size="xs", mb="md"
        ),
    ]


def region_groups(
    state: State,
    node_ids: Sequence[str],
    backends: Mapping[str, Backend],
    *,
    row: bool = False,
) -> tuple[list, list[str]]:
    """Return the controls of the group nodes placed in a region on every page (``build(regions=...)``), in the order given, with a note per one the state lacks (a link renamed or dropped it), and the ids drawn.

    Parameters
    ----------
    state
        The cockpit state.
    node_ids
        The group nodes of the region, in order.
    backends
        The backends, by id.
    row
        If True, the groups side by side and their controls in a row (the top band and
        the bottom panel); else one under the other (the sidebar and the aside).
    """
    nodes = index(state)
    shown = [n for n in node_ids if n in nodes and is_group(nodes[n])]
    parts: list
    if row:
        parts = [
            html.Div(
                controls_panel(state, node_id, backends),
                className="ck-region-group",
            )
            for node_id in shown
        ]
        parts = [html.Div(parts, className="ck-region-row")] if parts else []
    else:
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
