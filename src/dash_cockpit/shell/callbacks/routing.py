"""The routing callbacks: the link into the state store, the page drawn from the path, each tile's ``resolved`` store, and the colour scheme, the tiles' widths and the sidebar in the browser."""

from dash import Dash, Input, Output, State, ctx, no_update

from dash_cockpit.core.pages import page_of as app_page_of
from dash_cockpit.core.saved import decode_link
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import (
    index,
    on_page,
    page_of,
)
from dash_cockpit.core.state import pages as state_pages
from dash_cockpit.kit.ids import pattern
from dash_cockpit.shell import clientside, nav, page, panels, tile
from dash_cockpit.shell.context import Cockpit


def register_routing(app: Dash, cockpit: Cockpit) -> None:
    """Register hydrate, page, router and the clientside scheme, measure and sidebar."""
    backends, start, options = cockpit.backends, cockpit.start, cockpit.options
    pages = options.pages
    in_sidebar = options.page_links == "sidebar"
    left = options.in_region("left")

    @app.callback(
        Output("ck-state", "data"),
        Output("ck-url", "pathname"),
        Output("ck-notes", "children"),
        Input("ck-url", "search"),
        State("ck-state", "data"),
    )
    def hydrate(search: str | None, current: dict | None) -> tuple:
        if current is not None:
            return no_update, no_update, no_update
        found, page, notes = decode_link(search)
        if found is None:
            return start, no_update, ("Link: " + "; ".join(notes)) if notes else ""
        known = (
            [p.id for p in pages] if pages else [p["id"] for p in state_pages(found)]
        )
        path = "/" + page if page in known else no_update
        return found, path, ("Link: " + "; ".join(notes)) if notes else ""

    @app.callback(
        Output("ck-main", "children"),
        Output("ck-navbar", "children"),
        Output("ck-nav", "children"),
        Output("ck-nav-rail", "children"),
        Output("ck-drawn", "data"),
        Input("ck-url", "pathname"),
        Input("ck-state", "data"),
        State("ck-drawn", "data"),
    )
    def draw_page(
        pathname: str | None, state: CockpitState | None, drawn: list | None
    ) -> tuple:
        if state is None:
            return (no_update,) * 5
        # the groups shown on every page first, then the page's own
        fixed, fixed_ids = panels.sidebar_groups(state, left, backends)
        if pages:
            shown = app_page_of(pages, pathname)
            if shown is None:  # pages is not empty
                return (no_update,) * 5
            main, navbar, drawn_ids = page.app_page(
                state,
                shown,
                list(pages),
                backends,
                grid=options.in_grid(shown.id),
                apart=fixed_ids,
            )
            signature = [
                shown.id,
                [*fixed_ids, *drawn_ids],
                [p.id for p in pages],
                page.arrangement(state, drawn_ids, backends),
            ]
            if signature == drawn:
                return (no_update,) * 5
            items = [(p.id, p.label) for p in pages]
            return (
                main,
                nav.stacked(fixed, navbar),
                nav.links(items, shown.id, sidebar=in_sidebar),
                nav.rail(items, shown.id),
                signature,
            )
        current = page_of(state, pathname)
        drawn_ids = on_page(state, current)
        signature = [
            current,
            [*fixed_ids, *drawn_ids],
            [p["id"] for p in state_pages(state)],
            page.arrangement(state, drawn_ids, backends),
        ]
        if signature == drawn:
            return (no_update,) * 5
        # the page group's controls, after its choice of layout template (several declared)
        navbar = (
            [
                *panels.layout_choice(state, current, backends),
                *panels.controls_panel(state, current, backends),
            ]
            if current and current not in fixed_ids
            else []
        )
        return (
            page.main(state, current, backends, grid=options.in_grid(current)),
            nav.stacked(fixed, navbar),
            nav.nav(state, current, backends, sidebar=in_sidebar),
            nav.rail(nav.page_items(state, backends), current),
            signature,
        )

    # the colour scheme: the browser's choice, else the system's, into Mantine and ck-theme
    app.clientside_callback(
        clientside.SCHEME,
        Output("ck-scheme", "data"),
        Output("ck-scheme-choice", "value"),
        Output("ck-provider", "forceColorScheme"),
        Output("ck-theme", "data"),
        Input("ck-scheme-choice", "value"),
        Input("ck-scheme", "data"),
    )

    # every tile's width once the page is drawn (the resize observer sends the changes)
    app.clientside_callback(
        clientside.MEASURE,
        Output("ck-width", "data"),
        Input("ck-drawn", "data"),
        prevent_initial_call=True,
    )

    # the sidebar collapsed or open, per browser; the tiles' widths follow (WIDTH_SCRIPT)
    app.clientside_callback(
        clientside.SIDEBAR,
        Output("ck-sidebar", "data"),
        Output("ck-burger-mobile", "opened"),
        Output("ck-burger-desktop", "opened"),
        Output("ck-appshell", "navbar"),
        Input("ck-burger-mobile", "opened"),
        Input("ck-burger-desktop", "opened"),
        Input("ck-sidebar", "data"),
    )

    @app.callback(
        Output(pattern("resolved", key=""), "data"),
        Input("ck-state", "data"),
        Input("ck-live", "data"),
        Input("ck-width", "data"),
        Input("ck-theme", "data"),
        State(pattern("resolved", key=""), "data"),
    )
    def router(
        state: CockpitState | None,
        live: str | None,
        widths: dict | None,
        scheme: str | None,
        held: list,
    ) -> list:
        outputs = ctx.outputs_list
        if state is None:
            return [no_update] * len(outputs)
        nodes = index(state)
        found = []
        for output, before in zip(outputs, held, strict=True):
            node_id = output["id"]["node"]
            # a tile whose slider is held is not redrawn under the hand; on release it is
            if node_id not in nodes or node_id == live:
                found.append(no_update)
                continue
            # a width within the same step as before: the same hash, no run
            width = (
                tile.width_step(widths.get(node_id))
                if isinstance(widths, dict)
                else None
            )
            now = tile.resolved(state, node_id, backends, width_px=width, theme=scheme)
            found.append(
                no_update if before and before.get("hash") == now["hash"] else now
            )
        return found
