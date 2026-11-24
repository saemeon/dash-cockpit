"""The settings callbacks: a control's change into its node, the drawn controls following the store, shown and hidden controls and sections, the settings panel (drawer or docked), "Own" and the choice of layout template."""

import dash_mantine_components as dmc
from dash import Dash, Input, Output, State, ctx, html, no_update

from dash_cockpit.core.backend import Event
from dash_cockpit.core.controls import coerce_one, visible
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import (
    handle_event,
    hook,
    index,
    inherited,
    own_controls,
    resolve,
    set_layout,
    set_values,
)
from dash_cockpit.kit.components import box_style, from_component, to_component
from dash_cockpit.kit.ids import pattern
from dash_cockpit.kit.patch import changes
from dash_cockpit.shell import clientside, panels, tile
from dash_cockpit.shell.callbacks import inputs
from dash_cockpit.shell.callbacks.inputs import drawn, log, triggered
from dash_cockpit.shell.context import Cockpit


def register_settings(app: Dash, cockpit: Cockpit) -> None:
    """Register sync, follow, shown, sections_shown, the clientside place, open, move, close and reopen settings, own and choose_layout."""
    backends = cockpit.backends
    # the groups placed in a region: their controls are drawn there
    placed = cockpit.options.regions
    # the aside holds the right region's groups: it stays for them when the settings close
    keep = bool(cockpit.options.in_region("right"))

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-rev", "data", allow_duplicate=True),
        Input(pattern("control"), "value"),
        State("ck-state", "data"),
        State("ck-rev", "data"),
        prevent_initial_call=True,
    )
    def sync(_: list, state: CockpitState | None, rev: int | None) -> tuple:
        if state is None:
            return no_update, no_update
        changed, moved = state, False
        touched = {(i["node"], i["key"]) for i, _ in triggered("control")}
        # every drawn control, not only the triggered ones: Dash drops the answer of a
        # call once a newer call of the same callback is sent, so a change may arrive
        # only with the next call, untriggered
        for id_, raw in drawn("control"):
            node_id, key = id_["node"], id_["key"]
            control = panels.settable(changed, node_id, backends).get(key)
            if control is None:
                if (node_id, key) in touched:
                    inputs.logger.warning(
                        "a value of an undeclared key dropped: node=%s key=%s",
                        node_id,
                        key,
                    )
                continue
            in_force = resolve(changed, node_id, backends)[0].get(key)
            # untouched and drawn as the store holds it: nothing to write
            if (node_id, key) not in touched and to_component(control, in_force) == raw:
                continue
            value = coerce_one(control, from_component(control, raw))[0]
            # a control that is only being drawn holds the value in force: nothing to write
            if in_force == value:
                continue
            changed = set_values(changed, node_id, {key: value})
            node = index(changed)[node_id]
            if hook(node, backends) is not None:
                event = Event(type="change", source=key, data=value)
                after, notes = handle_event(changed, node_id, event, backends)
                log(notes)
                # the hook changed more than this control: the drawn controls follow
                moved = moved or after != changed
                changed = after
        if changed is state:
            return no_update, no_update
        return changes(state, changed), ((rev or 0) + 1) if moved else no_update

    @app.callback(
        Output(pattern("control"), "value"),
        Input("ck-rev", "data"),
        State("ck-state", "data"),
        State(pattern("control"), "value"),
        prevent_initial_call=True,
    )
    def follow(_: int, state: CockpitState | None, drawn: list) -> list:
        outputs = ctx.outputs_list
        if state is None:
            return [no_update] * len(outputs)
        found = []
        for output, present in zip(outputs, drawn, strict=True):
            node_id, key = output["id"]["node"], output["id"]["key"]
            control = panels.settable(state, node_id, backends).get(key)
            if control is None:
                found.append(no_update)
                continue
            value = to_component(control, resolve(state, node_id, backends)[0].get(key))
            found.append(no_update if value == present else value)
        return found

    @app.callback(
        Output(pattern("box"), "style"),
        Input("ck-state", "data"),
        State(pattern("box"), "style"),
    )
    def shown(state: CockpitState | None, styles: list) -> list:
        outputs = ctx.outputs_list
        if state is None:
            return [no_update] * len(outputs)
        cache: dict[str, dict] = {}
        found = []
        for output, before in zip(outputs, styles, strict=True):
            node_id, key = output["id"]["node"], output["id"]["key"]
            if node_id not in cache:
                controls = list(panels.settable(state, node_id, backends).values())
                cache[node_id] = visible(controls, resolve(state, node_id, backends)[0])
            style = box_style(cache[node_id].get(key, True))
            found.append(no_update if style == before else style)
        return found

    @app.callback(
        Output(pattern("section"), "style"),
        Input("ck-state", "data"),
        State(pattern("section"), "style"),
    )
    def sections_shown(state: CockpitState | None, styles: list) -> list:
        outputs = ctx.outputs_list
        if state is None:
            return [no_update] * len(outputs)
        nodes = index(state)
        found = []
        for output, before in zip(outputs, styles, strict=True):
            node_id, name = output["id"]["node"], output["id"]["key"]
            node = nodes.get(node_id)
            if node is None or name.startswith(panels.FROM):
                found.append(no_update)
                continue
            members = [
                c
                for c in own_controls(node, backends)
                if c.section == name and not c.hidden
            ]
            flags = visible(members, resolve(state, node_id, backends)[0])
            style = panels.section_style(not members or any(flags.values()))
            found.append(no_update if style == before else style)
        return found

    # where the settings open: the browser's choice, kept in ck-place (local)
    app.clientside_callback(
        clientside.PLACE,
        Output("ck-place", "data"),
        Output("ck-place-choice", "value"),
        Input("ck-place-choice", "value"),
        Input("ck-place", "data"),
    )

    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in panels.PANEL),
        Output("ck-open", "data"),
        Input(pattern("menu", key="settings"), "n_clicks"),
        Input(pattern("menu", key="open"), "n_clicks"),
        State("ck-state", "data"),
        State("ck-place", "data"),
        prevent_initial_call=True,
    )
    def open_settings(
        _: list, __: list, state: CockpitState | None, place: str | None
    ) -> tuple:
        clicked = [i for i, n in triggered("menu") if n]
        node = (
            index(state).get(clicked[0]["node"])
            if clicked and state is not None
            else None
        )
        # a region's group has its controls there: drawn twice, their ids would clash
        if state is None or node is None or node["id"] in placed:
            return (no_update,) * (len(panels.PANEL) + 1)
        return *panels.panel(
            place,
            tile.title(node, backends),
            panels.body(state, node["id"], backends),
            keep=keep,
        ), node["id"]

    # the place switched while the settings are open: they move; closed (and on load),
    # the docked choice draws the rail
    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in panels.PANEL),
        Input("ck-place", "data"),
        State("ck-open", "data"),
        State("ck-state", "data"),
        State("ck-drawer", "opened"),
        State("ck-appshell", "aside"),
        State("ck-aside-panel", "style"),
        prevent_initial_call="initial_duplicate",
    )
    def move_settings(
        place: str | None,
        open_id: str | None,
        state: CockpitState | None,
        drawer: bool | None,
        docked: dict | None,
        style: dict | None,
    ) -> tuple:
        node = index(state).get(open_id) if state is not None and open_id else None
        if state is None or node is None or not panels.is_open(drawer, docked, style):
            found = panels.closed(place, keep=keep)
            # the aside of the right region stays as the app or the viewer left it
            return (*found[:5], no_update, found[6], no_update) if keep else found
        return panels.panel(
            place,
            tile.title(node, backends),
            panels.body(state, node["id"], backends),
            keep=keep,
        )

    # the docked settings closed: a rail, which keeps the node to open again
    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in panels.PANEL),
        Input("ck-aside-close", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_settings(n: int | None) -> tuple:
        if not n:
            return (no_update,) * len(panels.PANEL)
        return panels.closed("docked", keep=keep)

    if keep:
        # the aside of the right region folded to a rail, its settings closed
        @app.callback(
            *(Output(i, p, allow_duplicate=True) for i, p in panels.PANEL),
            Input("ck-aside-fold", "n_clicks"),
            prevent_initial_call=True,
        )
        def fold_aside(n: int | None) -> tuple:
            if not n:
                return (no_update,) * len(panels.PANEL)
            return panels.folded()

    # the rail's gear: the last node's settings again, else a hint; the aside of the
    # right region: its groups again
    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in panels.PANEL),
        Input("ck-aside-open", "n_clicks"),
        State("ck-open", "data"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def reopen_settings(
        n: int | None, open_id: str | None, state: CockpitState | None
    ) -> tuple:
        if not n:
            return (no_update,) * len(panels.PANEL)
        if keep:
            return panels.unfolded()
        return reopen("docked", open_id, state)

    # the header's layout icon: the settings closed if they show, else opened again
    # where the viewer chose (the drawer, or docked)
    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in panels.PANEL),
        Input("ck-toggle-right", "n_clicks"),
        State("ck-place", "data"),
        State("ck-open", "data"),
        State("ck-state", "data"),
        State("ck-drawer", "opened"),
        State("ck-appshell", "aside"),
        State("ck-aside-panel", "style"),
        prevent_initial_call=True,
    )
    def toggle_settings(
        n: int | None,
        place: str | None,
        open_id: str | None,
        state: CockpitState | None,
        drawer: bool | None,
        docked: dict | None,
        style: dict | None,
    ) -> tuple:
        if not n:
            return (no_update,) * len(panels.PANEL)
        if panels.is_open(drawer, docked, style):
            # ``closed`` leaves the drawer as it is (a place change); here it closes
            return (False, *panels.closed(place, keep=keep)[1:])
        return reopen(place, open_id, state)

    def reopen(
        place: str | None, open_id: str | None, state: CockpitState | None
    ) -> tuple:
        """Return the settings of the node open last where ``place`` says, else a hint."""
        node = index(state).get(open_id) if state is not None and open_id else None
        if state is None or node is None:
            hint = dmc.Text(
                [
                    "Click a tile's ",
                    html.Span(
                        tile.icon("settings"), style={"verticalAlign": "text-bottom"}
                    ),
                    " to see its panels.",
                ],
                c="dimmed",
                size="sm",
            )
            return panels.panel(place, "Settings", [hint], keep=keep)
        return panels.panel(
            place,
            tile.title(node, backends),
            panels.body(state, node["id"], backends),
            keep=keep,
        )

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-drawer-body", "children", allow_duplicate=True),
        Output("ck-aside-body", "children", allow_duplicate=True),
        Input(pattern("own"), "checked"),
        State("ck-state", "data"),
        State("ck-place", "data"),
        prevent_initial_call=True,
    )
    def own(_: list, state: CockpitState | None, place: str | None) -> tuple:
        if state is None:
            return no_update, no_update, no_update
        changed, last = state, None
        for id_, checked in triggered("own"):
            node_id, key = id_["node"], id_["key"]
            node = index(changed).get(node_id)
            if node is None or key not in {
                c.key for c in inherited(changed, node_id, backends)
            }:
                continue
            held = key in (node.get("values") or {})
            if bool(checked) == held:
                continue
            value = resolve(changed, node_id, backends)[0].get(key) if checked else None
            changed, last = set_values(changed, node_id, {key: value}), node_id
        if last is None:
            return no_update, no_update, no_update
        drawn = panels.body(changed, last, backends)
        return (
            (changes(state, changed), no_update, drawn)
            if place == "docked"
            else (changes(state, changed), drawn, no_update)
        )

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Input(pattern("layout"), "value"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def choose_layout(_: list, state: CockpitState | None) -> object:
        if state is None:
            return no_update
        changed = state
        for id_, name in triggered("layout"):
            if isinstance(name, str):
                changed = set_layout(changed, id_["node"], name, backends)
        return changes(state, changed)
