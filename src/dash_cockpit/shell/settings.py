"""The settings of one node, drawn from the store: its own controls, and an "Own" switch per inherited key."""

from collections.abc import Mapping

import dash_mantine_components as dmc

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.controls import Control
from dash_cockpit.core.state import (
    State,
    index,
    inherited,
    own_controls,
    resolve,
    template,
)
from dash_cockpit.kit.components import control_box
from dash_cockpit.kit.ids import cid
from dash_cockpit.shell.frame import controls_panel, sectioned, with_choices

#: The prefix of the keys of the inherited controls' sections.
FROM = "from:"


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
                ),
            ]
            if own
            else [switch]
        )
    return [*parts, *sectioned(node_id, above, drawn, prefix=FROM)]


def layout_choice(state: State, node_id: str, backends: Mapping[str, Backend]) -> list:
    """Return the choice of a group node's layout template, when its group declares several (else nothing)."""
    node = index(state).get(node_id)
    backend = backends.get(node.get("backend")) if node else None
    group = (
        backend.groups.get(node.get("group"))
        if backend and "view" not in node
        else None
    )
    chosen = template(node, backends) if node else None
    if group is None or chosen is None or len(group.layouts) < 2:
        return []
    names = list(group.layouts)
    return [
        dmc.Text("Layout", size="sm", fw=500),
        dmc.SegmentedControl(
            id=cid(node_id, "layout"), data=names, value=chosen[0], size="xs", mb="md"
        ),
    ]
