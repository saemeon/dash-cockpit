"""The action callbacks: a figure's events, action buttons and element parts into the node's ``on_event``, a view's menu items, a tile's download and "About", and the link."""

from collections.abc import Mapping
from typing import cast

from dash import Dash, Input, Output, State, ctx, no_update

from dash_cockpit.core.backend import Backend, Event
from dash_cockpit.core.saved import encode_link, too_long
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import (
    handle_event,
    index,
)
from dash_cockpit.kit.ids import part_pattern, pattern, redrawn
from dash_cockpit.kit.patch import changes
from dash_cockpit.shell import clientside, export, tile
from dash_cockpit.shell.callbacks.inputs import log, triggered
from dash_cockpit.shell.context import Cockpit
from dash_cockpit.shell.deployment import deployment


def _figure_events(node: Mapping, backends: Mapping[str, Backend]) -> tuple[str, ...]:
    """Return the figure events a tile's view asks for (none for a group or an unknown view)."""
    backend = backends.get(node.get("backend"))
    view = (
        backend.views.get(node.get("view"))
        if backend is not None and "view" in node
        else None
    )
    return tuple(view.events) if view is not None else ()


def _events(
    state: CockpitState, backends: Mapping[str, Backend]
) -> list[tuple[str, Event | None, bool | None]]:
    """Return the events of the triggered inputs of the events callback: ``(node, event, moving)``.

    ``moving`` is True for a slider that moves, False for one released, None otherwise.
    A part's value equal to the one it was drawn with is a redraw, and dropped; so are
    figure events the view does not ask for.
    """
    nodes = index(state)
    found: list[tuple[str, Event | None, bool | None]] = []
    for prop_id, id_ in ctx.triggered_prop_ids.items():
        value = next(
            (t["value"] for t in ctx.triggered if t["prop_id"] == prop_id), None
        )
        prop = prop_id.rsplit(".", 1)[-1]
        if id_ == "ck-relayout":
            moved = value if isinstance(value, dict) else {}
            node = nodes.get(moved.get("node"))
            if node is not None and "relayout" in _figure_events(node, backends):
                event = Event(
                    type="relayout", source=moved.get("key", ""), data=moved.get("data")
                )
                found.append((node["id"], event, None))
            continue
        if not isinstance(id_, dict) or id_.get("node") not in nodes:
            continue
        node = nodes[id_["node"]]
        if "on" in id_:  # a part of an element
            on = id_["on"]
            if on == "drag" and prop == "value":
                moving = False  # released: the tile is redrawn, whatever the value
            else:
                moving = True if on == "drag" else None
            if on == "click" and not value:
                continue
            data = {
                "target": id_["target"],
                "action": id_["action"],
                "value": None if on == "click" else value,
            }
            event = Event(type="element", source=id_["key"], data=data)
            if on != "click" and (value is None or redrawn(id_, value)):
                if moving is False:
                    found.append((node["id"], None, False))
                continue
            found.append((node["id"], event, moving))
            continue
        if not value:
            continue
        kind = {"clickData": "click", "selectedData": "select", "n_clicks": "action"}[
            prop
        ]
        if kind != "action" and kind not in _figure_events(node, backends):
            continue
        found.append(
            (node["id"], Event(type=kind, source=id_["key"], data=value), None)
        )
    # a release after its moves: last, so the tile is redrawn at the end
    found.sort(key=lambda item: item[2] is False)
    return found


def register_actions(app: Dash, cockpit: Cockpit) -> None:
    """Register the clientside relayout, events, menu_item, download, about and link."""
    backends, exporters, memo = (
        cockpit.backends,
        cockpit.options.exporters,
        cockpit.memo,
    )

    # a figure's zoom or pan, in the browser: the drawing's own (autosize) and a redraw's
    # (none) are dropped there, so a figure costs no request until the user moves it
    app.clientside_callback(
        clientside.RELAYOUT,
        Output("ck-relayout", "data"),
        Input(pattern("el"), "relayoutData"),
        prevent_initial_call=True,
    )

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-rev", "data", allow_duplicate=True),
        Output("ck-live", "data"),
        Input(pattern("el"), "clickData"),
        Input(pattern("el"), "selectedData"),
        Input(pattern("action"), "n_clicks"),
        Input(part_pattern("click"), "n_clicks"),
        Input(part_pattern("release"), "value"),
        Input(part_pattern("drag"), "drag_value"),
        Input(part_pattern("drag"), "value"),
        Input("ck-relayout", "data"),
        State("ck-state", "data"),
        State("ck-rev", "data"),
        State("ck-live", "data"),
        prevent_initial_call=True,
    )
    def events(*args: object) -> tuple:
        state = cast(CockpitState | None, args[-3])
        rev, live = cast(int | None, args[-2]), args[-1]
        if state is None:
            return no_update, no_update, no_update
        changed, held = state, live
        for node_id, event, moving in _events(state, backends):
            if moving:
                held = node_id
            elif moving is False and held == node_id:
                held = None
            if event is None or node_id not in index(changed):
                continue
            changed, notes = handle_event(changed, node_id, event, backends)
            log(notes)
        live_out = held if held != live else no_update
        if changed == state:
            return no_update, no_update, live_out
        return changes(state, changed), (rev or 0) + 1, live_out

    # an item of a view's own menu: an event of type "menu" for the tile's on_event
    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-rev", "data", allow_duplicate=True),
        Input(pattern("custom"), "n_clicks"),
        State("ck-state", "data"),
        State("ck-rev", "data"),
        prevent_initial_call=True,
    )
    def menu_item(_: list, state: CockpitState | None, rev: int | None) -> tuple:
        clicked = [i for i, n in triggered("custom") if n]
        if not clicked or state is None or clicked[0]["node"] not in index(state):
            return no_update, no_update
        event = Event(type="menu", source=clicked[0]["key"], data=None)
        changed, notes = handle_event(state, clicked[0]["node"], event, backends)
        log(notes)
        if changed == state:
            return no_update, no_update
        return changes(state, changed), (rev or 0) + 1

    @app.callback(
        Output("ck-download", "data"),
        Output("ck-notes", "children", allow_duplicate=True),
        Input(pattern("menu", key="download"), "n_clicks"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def download(_: list, state: CockpitState | None) -> tuple:
        clicked = [i for i, n in triggered("menu") if n]
        if not clicked or state is None:
            return no_update, no_update
        found = export.download(
            state,
            clicked[0]["node"],
            backends,
            exporters,
            memo=memo,
            deployment=deployment(),
        )
        if found is None:
            return no_update, "Nothing to download for this tile."
        return found, ""

    @app.callback(
        Output("ck-about", "opened"),
        Output("ck-about", "title"),
        Output("ck-about-body", "children"),
        Input(pattern("menu", key="about"), "n_clicks"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def about(_: list, state: CockpitState | None) -> tuple:
        clicked = [i for i, n in triggered("menu") if n]
        node = (
            index(state).get(clicked[0]["node"])
            if clicked and state is not None
            else None
        )
        if node is None:
            return no_update, no_update, no_update
        return True, tile.title(node, backends), tile.about(node, backends)

    @app.callback(
        Output("ck-copy", "content"),
        Output("ck-link", "href"),
        Output("ck-notes", "children", allow_duplicate=True),
        Input("ck-copy", "n_clicks"),
        State("ck-state", "data"),
        State("ck-url", "pathname"),
        State("ck-url", "href"),
        State("ck-sparse", "checked"),
        prevent_initial_call=True,
    )
    def link(
        _: int,
        state: CockpitState | None,
        pathname: str | None,
        href: str | None,
        follow: bool,
    ) -> tuple:
        if state is None:
            return no_update, no_update, no_update
        shown = cockpit.page(state, pathname)
        page = shown.id if shown is not None else None
        query = encode_link(state, backends, page=page, follow_defaults=bool(follow))
        # pinned stays pinned: a link too long is refused, never written sparse instead
        if problem := too_long(query):
            return "", "", f"No link: {problem}. Save a preset instead."
        base = (href or "").split("?")[0].split("#")[0]
        return base + query, base + query, ""
