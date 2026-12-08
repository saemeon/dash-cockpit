"""The tile callbacks: a tile's body from ``run_node`` when its ``resolved`` store changes, again on "Refresh" or its view's timer."""

from typing import cast

import flask
from dash import MATCH, Dash, Input, Output, State, ctx, no_update

from dash_cockpit.core.elements import note
from dash_cockpit.core.shared import digest
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import (
    run_node,
)
from dash_cockpit.kit.ids import pattern
from dash_cockpit.kit.renderers import render_elements
from dash_cockpit.shell import clientside
from dash_cockpit.shell import tile as tile_frame
from dash_cockpit.shell.context import Cockpit
from dash_cockpit.shell.deployment import deployment
from dash_cockpit.shell.tile import info_button


def register_tiles(app: Dash, cockpit: Cockpit) -> None:
    """Register tile, refresh and tick (each writes the tile's ``result``), and the clientside show (the result into the body, for the current hash only)."""
    backends, elements = cockpit.backends, cockpit.options.elements
    memo, results = cockpit.memo, cockpit.results

    def result(
        found: dict | None, state: CockpitState, node_id: str, *, again: bool = False
    ) -> dict:
        """Return a tile's answer: its body, and the hash of the values it ran for.

        The hash is made here, from the state the tile runs on; the client's is not
        read. Of the client's ``resolved`` data only the measured width and the colour
        scheme are taken, each checked.
        """
        sent = found if isinstance(found, dict) else {}
        width = tile_frame.width_step(sent.get("width_px"))
        scheme = "dark" if sent.get("theme") == "dark" else "light"
        ran = tile_frame.resolved(
            state, node_id, backends, width_px=width, theme=scheme
        )["hash"]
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

        # kept by the tile's run inputs (the hash of the state it runs on) and by who
        # asks (user, language): the same tile on another page, or back on this one, is
        # drawn without running again; a refresh runs. The request's id is new with
        # every request, so it is no part of the key
        asker = {k: v for k, v in request.items() if k != "request_id"}
        key = (node_id, ran, digest(asker))
        if again or not sent:
            found_elements = compute()
            results.put(key, found_elements)
        else:
            try:
                found_elements = cast(list, results.get(key, compute))
            except TimeoutError:
                # another request still runs this tile: a note, never an error
                found_elements = [
                    note(
                        f"Still running after {results.timeout:g} s in another"
                        " request: Refresh later."
                    )
                ]
        # an error's traceback only where Dash shows its own: an app run with debug
        details = flask.has_app_context() and bool(flask.current_app.debug)
        body = render_elements(
            found_elements,
            node_id,
            renderers=elements,
            theme=scheme,
            details=details,
            info=info_button,
        )
        # a tile drawn before the router filled it has no hash yet: the browser shows
        # an answer without one only there
        return {"hash": ran if sent else None, "body": body}

    # each answer into the tile's result; the browser shows it only for the current hash
    @app.callback(
        Output(pattern("result", node=MATCH, key=""), "data"),
        Input(pattern("resolved", node=MATCH, key=""), "data"),
        State("ck-state", "data"),
    )
    def tile(found: dict | None, state: CockpitState | None) -> object:
        if state is None:
            return no_update
        return result(found, state, ctx.outputs_list["id"]["node"])

    app.clientside_callback(
        clientside.SHOW,
        Output(pattern("body", node=MATCH, key=""), "children"),
        Input(pattern("result", node=MATCH, key=""), "data"),
        State(pattern("resolved", node=MATCH, key=""), "data"),
        prevent_initial_call=True,
    )

    # "Refresh" in a tile's menu, and a view's timer: the tile runs again, nothing else
    @app.callback(
        Output(pattern("result", node=MATCH, key=""), "data", allow_duplicate=True),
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
        return result(found, state, ctx.outputs_list["id"]["node"], again=True)

    @app.callback(
        Output(pattern("result", node=MATCH, key=""), "data", allow_duplicate=True),
        Input(pattern("interval", node=MATCH, key=""), "n_intervals"),
        State(pattern("resolved", node=MATCH, key=""), "data"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def tick(n: int | None, found: dict | None, state: CockpitState | None) -> object:
        if not n or state is None or not found:
            return no_update
        return result(found, state, ctx.outputs_list["id"]["node"], again=True)
