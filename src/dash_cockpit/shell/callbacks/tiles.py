"""The tile callbacks: a tile's body from ``run_node`` when its ``resolved`` store changes, again on "Refresh" or its view's timer."""

from typing import cast

from dash import MATCH, Dash, Input, Output, State, ctx, no_update

from dash_cockpit.core.shared import digest
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import (
    run_node,
)
from dash_cockpit.kit.ids import pattern
from dash_cockpit.kit.renderers import render_elements
from dash_cockpit.shell.context import Cockpit
from dash_cockpit.shell.deployment import deployment


def register_tiles(app: Dash, cockpit: Cockpit) -> None:
    """Register tile, refresh and tick."""
    backends, elements = cockpit.backends, cockpit.options.elements
    memo, results = cockpit.memo, cockpit.results

    def body(
        found: dict | None, state: CockpitState, node_id: str, *, again: bool = False
    ) -> list:
        width = found.get("width_px") if isinstance(found, dict) else None
        scheme = found.get("theme") if isinstance(found, dict) else None
        request = deployment()

        def compute() -> list:
            return run_node(
                state,
                node_id,
                backends,
                width_px=width,
                memo=memo,
                theme=scheme,
                deployment=request,
            )

        # kept by the tile's run inputs (its resolved hash): the same tile on another
        # page, or back on this one, is drawn without running again; a refresh runs
        key = (
            node_id,
            found.get("hash") if isinstance(found, dict) else None,
            digest(request),
        )
        if again or key[1] is None:
            found_elements = compute()
            results.put(key, found_elements)
        else:
            found_elements = cast(list, results.get(key, compute))
        return render_elements(
            found_elements, node_id, renderers=elements, theme=scheme
        )

    @app.callback(
        Output(pattern("body", node=MATCH, key=""), "children"),
        Input(pattern("resolved", node=MATCH, key=""), "data"),
        State("ck-state", "data"),
    )
    def tile(found: dict | None, state: CockpitState | None) -> object:
        if state is None:
            return no_update
        return body(found, state, ctx.outputs_list["id"]["node"])

    # "Refresh" in a tile's menu, and a view's timer: the tile runs again, nothing else
    @app.callback(
        Output(pattern("body", node=MATCH, key=""), "children", allow_duplicate=True),
        Input(pattern("menu", node=MATCH, key="refresh"), "n_clicks"),
        State(pattern("resolved", node=MATCH, key=""), "data"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def refresh(
        n: int | None, found: dict | None, state: CockpitState | None
    ) -> object:
        if not n or state is None or not found:
            return no_update
        return body(found, state, ctx.outputs_list["id"]["node"], again=True)

    @app.callback(
        Output(pattern("body", node=MATCH, key=""), "children", allow_duplicate=True),
        Input(pattern("interval", node=MATCH, key=""), "n_intervals"),
        State(pattern("resolved", node=MATCH, key=""), "data"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def tick(n: int | None, found: dict | None, state: CockpitState | None) -> object:
        if not n or state is None or not found:
            return no_update
        return body(found, state, ctx.outputs_list["id"]["node"], again=True)
