"""The routing callbacks: the link into the state store, the page drawn from the path, each tile's ``resolved`` store, and the colour scheme, the tiles' widths and the sidebar in the browser."""

from dash import Dash, Input, Output, State, ctx, no_update

from dash_cockpit.core.saved import decode_link
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import (
    index,
)
from dash_cockpit.kit.ids import pattern
from dash_cockpit.shell import clientside, nav, page, panels, tile
from dash_cockpit.shell.context import Cockpit


def register_routing(app: Dash, cockpit: Cockpit) -> None:
    """Register hydrate, page, router and the clientside scheme, measure, sidebar and rail."""
    backends, start, options = cockpit.backends, cockpit.start, cockpit.options
    in_sidebar = options.page_links == "sidebar"
    left = options.in_region("left")
    # the regions beside the sidebar, each drawn into its part where the app has one
    others = [
        (r, part, options.in_region(r))
        for r, part in (
            ("top", "ck-top"),
            ("bottom", "ck-bottom"),
            ("right", "ck-right"),
        )
        if options.in_region(r)
    ]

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
        known = [p.id for p in cockpit.pages(found)]
        path = "/" + page if page in known else no_update
        return found, path, ("Link: " + "; ".join(notes)) if notes else ""

    @app.callback(
        Output("ck-main", "children"),
        Output("ck-navbar", "children"),
        Output("ck-nav", "children"),
        Output("ck-nav-rail", "children"),
        Output("ck-drawn", "data"),
        *(Output(part, "children") for _, part, _ in others),
        Input("ck-url", "pathname"),
        Input("ck-state", "data"),
        State("ck-drawn", "data"),
    )
    def draw_page(
        pathname: str | None, state: CockpitState | None, drawn: list | None
    ) -> tuple:
        size = 5 + len(others)
        if state is None:
            return (no_update,) * size
        # the groups shown on every page first, then the page's own
        fixed, fixed_ids = panels.region_groups(state, left, backends)
        drawn_regions = [
            panels.region_groups(state, ids, backends, row=r != "right")
            for r, _, ids in others
        ]
        region_ids = [n for _, ids in drawn_regions for n in ids]
        apart = [*fixed_ids, *region_ids]
        listed = cockpit.pages(state)
        shown = cockpit.page(state, pathname)
        current = shown.id if shown is not None else None
        drawn_ids = page.nodes(state, shown, backends, apart=apart)
        signature = [
            current,
            [*apart, *drawn_ids],
            [p.id for p in listed],
            page.arrangement(state, drawn_ids, backends),
        ]
        if signature == drawn:
            return (no_update,) * size
        main, navbar = page.draw(
            state,
            shown,
            listed,
            backends,
            grid=options.in_grid(current),
            apart=apart,
        )
        items = [(p.id, p.label) for p in listed]
        return (
            main,
            nav.stacked(fixed, navbar),
            nav.links(items, current, sidebar=in_sidebar),
            nav.rail(items, current, {p.id: p.icon for p in listed if p.icon}),
            signature,
            *(parts for parts, _ in drawn_regions),
        )

    # a page change frees a held slider: its tile runs again
    app.clientside_callback(
        clientside.FREE,
        Output("ck-live", "data", allow_duplicate=True),
        Input("ck-url", "pathname"),
        prevent_initial_call=True,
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

    # the sidebar's panel folded or open, per browser; the tiles' widths follow
    # (WIDTH_SCRIPT). A page with an empty panel: the rail alone, no layout icon
    desktop = "false" if "left" in options.collapsed else "true"
    app.clientside_callback(
        clientside.SIDEBAR.replace("__DESKTOP__", desktop),
        Output("ck-sidebar", "data"),
        Output("ck-burger-mobile", "opened"),
        Output("ck-appshell", "navbar"),
        Output("ck-toggle-left", "style"),
        Input("ck-burger-mobile", "opened"),
        Input("ck-toggle-left", "n_clicks"),
        Input("ck-sidebar", "data"),
        Input("ck-navbar", "children"),
    )

    # the current page's icon in the rail folds and unfolds the panel
    app.clientside_callback(
        clientside.RAIL.replace("__DESKTOP__", desktop),
        Output("ck-sidebar", "data", allow_duplicate=True),
        Input(nav.RAIL_CURRENT, "n_clicks"),
        State("ck-sidebar", "data"),
        State("ck-navbar", "children"),
        prevent_initial_call=True,
    )

    # a loaded preset's landing: its page, then its tile scrolled into view
    app.clientside_callback(
        clientside.LANDING,
        Output("ck-url", "pathname", allow_duplicate=True),
        Input("ck-landing", "data"),
        prevent_initial_call=True,
    )

    # the header's layout icons show whether each side is open
    app.clientside_callback(
        clientside.LAYOUT_ICONS,
        Output("ck-ico-left", "className"),
        Output("ck-ico-right", "className"),
        Input("ck-appshell", "navbar"),
        Input("ck-appshell", "aside"),
        Input("ck-drawer", "opened"),
        Input("ck-aside-panel", "style"),
    )

    # the bottom panel open or shut, per browser
    if options.in_region("bottom"):
        app.clientside_callback(
            clientside.BOTTOM.replace(
                "__OPEN__", "false" if "bottom" in options.collapsed else "true"
            ),
            Output("ck-panel", "data"),
            Output("ck-appshell", "footer"),
            Output("ck-ico-bottom", "className"),
            Input("ck-toggle-bottom", "n_clicks"),
            Input("ck-panel", "data"),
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
