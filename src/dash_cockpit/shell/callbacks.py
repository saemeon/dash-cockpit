"""The shell's callbacks, a fixed set registered at build; every one reads the state store ``ck-state``.

1. hydrate: the link (``?s=``) or the start state into the store, once, on load;
2. page: the main area, navbar and page links, redrawn only when the page's nodes change;
3. router: each tile's ``resolved`` store (its values, its measured width,
   ``ck-width``, in steps, and the colour scheme ``ck-theme``: a switch re-runs every
   tile), updated only where its hash changed; scheme: the header's choice (light, dark,
   auto) kept in ``ck-scheme`` (local), the scheme in force into Mantine and
   ``ck-theme``, clientside; sidebar: a burger collapses or opens the navbar, kept in
   ``ck-sidebar`` (local), clientside;
4. tile (``MATCH``): a tile's body from ``run_node``, one request per changed tile, the
   groups' shared steps kept in one memo (``core.shared.Memo``) that the tiles share;
   refresh (``MATCH``): the menu's "Refresh" or a view's timer (``View.refresh``) runs
   the tile again at its ``resolved`` values (its group's shared step stays kept);
5. sync: a control's change into the node it belongs to, then its ``on_event``
   (``"change"``);
6. menu item: an item of a view's own menu (``View.menu``) as an event of type
   ``"menu"``; events: a figure's click, selection or zoom (those its view asks for), an action
   button, a part of a project's element: the node's ``on_event``, its changes written
   into the nearest declaring node; a slider part that moves holds its tile (``ck-live``:
   the router skips it) until it is released; follow: after a change made
   elsewhere than in a control (``ck-rev``), the drawn controls take the stored values;
   shown: each control's box shown while its ``when`` holds, each section while one of
   its controls is;
7. settings: a node's controls in the drawer or docked beside the page (the AppShell's
   aside), as the viewer chose (``ck-place``, local; the header's control, clientside;
   a switch moves open settings); docked and closed, a rail whose gear opens them
   again; own: an "Own" switch copies or drops a key;
   layout: a group's choice of layout template into its node (the page redraws);
8. download: a tile's export, server-side; about: a tile's view and backend in the
   app's one dialog;
9. link: the pinned (or sparse) link into the clipboard; one too long is refused with a
   note;
10. report (with dash-reportbuilder): the dialog opened with every tile, the page's
    checked; its "Download" builds the report server-side.
"""

import json
import logging
from collections.abc import Callable, Mapping

import dash_mantine_components as dmc
from dash import MATCH, Dash, Input, Output, State, ctx, no_update

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.controls import coerce_one, visible
from dash_cockpit.core.pages import Page, in_region, placed
from dash_cockpit.core.pages import page_of as app_page_of
from dash_cockpit.core.saved import decode_link, encode_link, too_long
from dash_cockpit.core.shared import Memo, digest
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import (
    handle_event,
    hook,
    index,
    inherited,
    own_controls,
    resolve,
    run_node,
    set_layout,
    set_values,
)
from dash_cockpit.core.state import pages as state_pages
from dash_cockpit.kit.components import box_style, from_component, to_component
from dash_cockpit.kit.ids import part_pattern, pattern, redrawn
from dash_cockpit.kit.renderers import RENDERERS, render_elements
from dash_cockpit.shell import export, frame, reports, settings
from dash_cockpit.shell.deployment import deployment

#: The sidebar's width in pixels and the window width below which it overlays the page
#: (Mantine's breakpoint; ``shell.app.navbar``).
NAVBAR_WIDTH = 280
NAVBAR_BREAKPOINT = "sm"
#: The width in pixels of the sidebar collapsed on a large window: a rail of page icons.
NAVBAR_RAIL = 56
#: The docked settings' width in pixels (the AppShell's aside), and the width of the
#: rail they collapse to.
ASIDE_WIDTH = 360
RAIL_WIDTH = 44
#: The style of a part shown, and of one hidden.
SHOWN: dict = {}
HIDDEN = {"display": "none"}


def aside(opened: bool, *, rail: bool = False) -> dict:
    """Return the AppShell's ``aside``: the docked settings open, collapsed to a rail (``rail``, large windows only), or collapsed."""
    return {
        "width": ASIDE_WIDTH if opened or not rail else RAIL_WIDTH,
        "breakpoint": NAVBAR_BREAKPOINT,
        "collapsed": {"mobile": not opened, "desktop": not (opened or rail)},
    }


def is_open(drawer: bool | None, docked: Mapping | None) -> bool:
    """Return whether a node's settings are showing: the drawer opened, or the aside open (not collapsed, not a rail)."""
    docked = docked or {}
    collapsed = (docked.get("collapsed") or {}).get("desktop", True)
    return bool(drawer) or (not collapsed and docked.get("width") == ASIDE_WIDTH)


def panel(place: str | None, title: object, body: object) -> tuple:
    """Return a node's settings shown where the viewer chose (``ck-place``): the drawer's ``opened``, ``title`` and body, the aside's title and body, the AppShell's ``aside`` and the styles of the aside's panel and rail; the other place emptied, so no control is drawn twice."""
    if place == "docked":
        return False, no_update, [], title, body, aside(True), SHOWN, HIDDEN
    return True, title, body, no_update, [], aside(False), no_update, no_update


def closed(place: str | None) -> tuple:
    """Return the settings closed (the outputs of ``panel``): docked, the aside a rail whose ``⚙`` opens them again; in the drawer, the aside collapsed."""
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

logger = logging.getLogger("dash_cockpit")


def _triggered(kind: str) -> list[tuple[dict, object]]:
    """Return ``(id, value)`` of each triggered pattern input of a role, read from the inputs."""
    ids = [
        i
        for i in ctx.triggered_prop_ids.values()
        if isinstance(i, dict) and i.get("role") == kind
    ]
    values = {
        json.dumps(item["id"], sort_keys=True): item.get("value")
        for group in ctx.inputs_list
        for item in (group if isinstance(group, list) else [group])
    }
    return [(i, values.get(json.dumps(dict(i), sort_keys=True))) for i in ids]


#: In the browser: the triggered figure's ``relayoutData`` as ``{node, key, data, n}``,
#: unless it is empty or only ``autosize`` (a figure being drawn).
RELAYOUT = """
function () {
    const ctx = window.dash_clientside.callback_context;
    const moved = ctx.triggered.filter(t => t.value && Object.keys(t.value).some(k => k !== "autosize"));
    if (!moved.length) { return window.dash_clientside.no_update; }
    const t = moved[moved.length - 1];
    const id = JSON.parse(t.prop_id.slice(0, t.prop_id.lastIndexOf(".relayoutData")));
    return {node: id.node, key: id.key, data: t.value, n: Date.now()};
}
"""


#: In the browser: the colour scheme. The header's choice (light, dark, ``auto``: the
#: system's) is stored in ``ck-scheme`` (local); the stored choice draws the control on
#: load. The scheme in force goes to Mantine and ``ck-theme``.
SCHEME = """
function (picked, stored) {
    const trigger = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || "";
    const fromControl = trigger.startsWith("ck-scheme-choice");
    let choice = fromControl ? picked : stored;
    if (choice !== "light" && choice !== "dark") { choice = "auto"; }
    const system = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    const scheme = choice === "auto" ? system : choice;
    const nu = window.dash_clientside.no_update;
    return [fromControl ? choice : nu, fromControl ? nu : choice, scheme, scheme];
}
"""


#: In the browser: every tile's width, measured once a page is drawn (``ck-drawn``), so
#: a page's first run has its widths even when a message of the resize observer was
#: lost in the page's first callbacks. After a short wait for the page to be laid out.
MEASURE = """
function (drawn) {
    const nu = window.dash_clientside.no_update;
    return new Promise(function (done) {
        setTimeout(function () {
            const found = window.dashCockpitWidths ? window.dashCockpitWidths() : {};
            done(Object.keys(found).length ? found : nu);
        }, DELAY);
    });
}
"""


#: In the browser: where a tile's settings open. The header's choice (drawer, docked)
#: is stored in ``ck-place`` (local); the stored choice draws the control on load.
PLACE = """
function (picked, stored) {
    const trigger = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || "";
    const fromControl = trigger.startsWith("ck-place-choice");
    let choice = fromControl ? picked : stored;
    if (choice !== "docked") { choice = "drawer"; }
    const nu = window.dash_clientside.no_update;
    return [fromControl ? choice : nu, fromControl ? nu : choice];
}
"""


#: In the browser: the sidebar. A burger's click is stored in ``ck-sidebar`` (local:
#: ``{"mobile": open, "desktop": open}``); the stored state draws the burgers and the
#: AppShell's navbar on load. Closed on a large window, the navbar is a rail of page
#: icons (``NAVBAR_RAIL``); on a small one, it is hidden.
SIDEBAR = """
function (mobile, desktop, stored) {
    const trigger = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || "";
    const fromBurger = trigger.startsWith("ck-burger");
    let open = Object.assign({mobile: false, desktop: true}, stored || {});
    if (trigger.startsWith("ck-burger-mobile")) { open.mobile = !!mobile; }
    if (trigger.startsWith("ck-burger-desktop")) { open.desktop = !!desktop; }
    const navbar = {width: open.desktop ? __FULL__ : __RAIL__, breakpoint: "__BREAKPOINT__", collapsed: {mobile: !open.mobile, desktop: false}};
    const nu = window.dash_clientside.no_update;
    return [fromBurger ? open : nu, open.mobile, open.desktop, navbar];
}
"""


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
) -> list[tuple[str, dict, bool | None]]:
    """Return the events of the triggered inputs of the events callback: ``(node, event, moving)``.

    ``moving`` is True for a slider that moves, False for one released, None otherwise.
    A part's value equal to the one it was drawn with is a redraw, and dropped; so are
    figure events the view does not ask for.
    """
    nodes = index(state)
    found = []
    for prop_id, id_ in ctx.triggered_prop_ids.items():
        value = next(
            (t["value"] for t in ctx.triggered if t["prop_id"] == prop_id), None
        )
        prop = prop_id.rsplit(".", 1)[-1]
        if id_ == "ck-relayout":
            node = nodes.get((value or {}).get("node"))
            if node is not None and "relayout" in _figure_events(node, backends):
                found.append(
                    (
                        node["id"],
                        {
                            "type": "relayout",
                            "source": value.get("key", ""),
                            "data": value.get("data"),
                        },
                        None,
                    )
                )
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
            event = {"type": "element", "source": id_["key"], "data": data}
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
            (node["id"], {"type": kind, "source": id_["key"], "data": value}, None)
        )
    # a release after its moves: last, so the tile is redrawn at the end
    found.sort(key=lambda item: item[2] is False)
    return found


def _log(notes: list[str]) -> None:
    for note in notes:
        logger.warning("write-back: %s", note)


def _register_reports(
    app: Dash,
    backends: Mapping[str, Backend],
    renderers: export.Renderers,
    current: Callable,
    page_tiles: Callable,
    pages: tuple[Page, ...],
) -> None:
    @app.callback(
        Output("ck-report-modal", "opened"),
        Output("ck-report-tiles", "children"),
        Output("ck-report-tiles", "value"),
        Output("ck-report-title", "value"),
        Input("ck-report", "n_clicks"),
        State("ck-state", "data"),
        State("ck-url", "pathname"),
        prevent_initial_call=True,
    )
    def open_report(n: int | None, state: dict | None, pathname: str | None) -> tuple:
        if not n or state is None:
            return no_update, no_update, no_update, no_update
        page = current(state, pathname)
        chosen = page_tiles(state, page)
        if chosen is not None:  # an app page: its tiles, its label
            return (
                True,
                reports.checkboxes(state, backends),
                chosen,
                next(p.label for p in pages if p.id == page),
            )
        node = index(state).get(page) if page else None
        title = frame.title(node, backends) if node else "Report"
        return (
            True,
            reports.checkboxes(state, backends),
            reports.page_tiles(state, page),
            title,
        )

    @app.callback(
        Output("ck-report-file", "data"),
        Output("ck-notes", "children", allow_duplicate=True),
        Output("ck-report-modal", "opened", allow_duplicate=True),
        Input("ck-report-go", "n_clicks"),
        State("ck-state", "data"),
        State("ck-report-tiles", "value"),
        State("ck-report-fmt", "value"),
        State("ck-report-title", "value"),
        prevent_initial_call=True,
    )
    def build_report(
        n: int | None,
        state: dict | None,
        chosen: list | None,
        fmt: str | None,
        title: str | None,
    ) -> tuple:
        if not n or state is None or not fmt:
            return no_update, no_update, no_update
        found, note_ = reports.download(
            state, chosen or [], fmt, (title or "")[:200], backends, renderers
        )
        return (found if found is not None else no_update), note_, found is None


def register(
    app: Dash,
    backends: Mapping[str, Backend],
    start: CockpitState,
    *,
    renderers: export.Renderers,
    elements: Mapping[str, Callable] = RENDERERS,
    report_dialog: bool = False,
    memo: Memo | None = None,
    pages: tuple[Page, ...] = (),
    grid: frozenset[str] = frozenset(),
    page_links: str = "header",
    regions: Mapping[str, str] | None = None,
) -> None:
    """Register the shell's callbacks on an app whose layout is ``shell.app.layout`` (with the report dialog if ``report_dialog``).

    Parameters
    ----------
    app
        The Dash app.
    backends
        The backends, by id.
    start
        The state the app starts with when the link holds none.
    renderers
        House-style files for downloads: ``export_kind -> (extension, function(table,
        title) -> bytes)``.
    elements
        The renderer of each element kind (``kit.renderers.with_kinds``).
    report_dialog
        If True, the layout has the report dialog and its callbacks are registered.
    memo
        Where the groups' shared steps are kept, for the tiles and downloads. None: a
        new one.
    pages
        The app's pages (``core.pages``); empty: the state's top-level groups.
    grid
        The pages (app page ids, or top-level group node ids) drawn in the optional
        layout grid (``shell.grid_hook``).
    page_links
        Where the page links are drawn: ``"header"`` (badges) or ``"sidebar"`` (links
        above the group controls); the layout holds ``ck-nav`` there.
    regions
        Groups placed by the app, group node id -> region (``core.pages.as_regions``):
        those in ``"left"`` show in the sidebar on every page, above the page's own
        groups.
    """
    in_sidebar = page_links == "sidebar"
    left = tuple(in_region(regions or {}, "left"))
    memo = Memo() if memo is None else memo
    # a tile's elements by node, run inputs and request: a tile on two pages runs once
    results = Memo(64)

    def current(state: dict, pathname: str | None) -> str | None:
        """Return the page a path shows: an app page's id, else a top-level group's."""
        if pages:
            return app_page_of(pages, pathname).id
        return frame.page_of(state, pathname)

    def page_tiles(state: dict, page: str | None) -> list[str] | None:
        """Return an app page's tiles in reading order; None without app pages."""
        found = next((p for p in pages if p.id == page), None)
        return [n for n, _ in placed(found, state)] if found is not None else None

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
    def page(pathname: str | None, state: dict | None, drawn: list | None) -> tuple:
        if state is None:
            return (no_update,) * 5
        # the groups shown on every page first, then the page's own
        fixed, fixed_ids = frame.sidebar_groups(state, left, backends)
        if pages:
            shown = app_page_of(pages, pathname)
            main, navbar, drawn_ids = frame.app_page(
                state,
                shown,
                list(pages),
                backends,
                grid=shown.id in grid,
                apart=fixed_ids,
            )
            signature = [
                shown.id,
                [*fixed_ids, *drawn_ids],
                [p.id for p in pages],
                frame.arrangement(state, drawn_ids, backends),
            ]
            if signature == drawn:
                return (no_update,) * 5
            items = [(p.id, p.label) for p in pages]
            return (
                main,
                frame.stacked(fixed, navbar),
                frame.links(items, shown.id, sidebar=in_sidebar),
                frame.rail(items, shown.id),
                signature,
            )
        current = frame.page_of(state, pathname)
        drawn_ids = frame.on_page(state, current)
        signature = [
            current,
            [*fixed_ids, *drawn_ids],
            [p["id"] for p in state_pages(state)],
            frame.arrangement(state, drawn_ids, backends),
        ]
        if signature == drawn:
            return (no_update,) * 5
        # the page group's controls, after its choice of layout template (several declared)
        navbar = (
            [
                *settings.layout_choice(state, current, backends),
                *frame.controls_panel(state, current, backends),
            ]
            if current and current not in fixed_ids
            else []
        )
        return (
            frame.main(state, current, backends, grid=current in grid),
            frame.stacked(fixed, navbar),
            frame.nav(state, current, backends, sidebar=in_sidebar),
            frame.rail(frame.page_items(state, backends), current),
            signature,
        )

    # the colour scheme: the browser's choice, else the system's, into Mantine and ck-theme
    app.clientside_callback(
        SCHEME,
        Output("ck-scheme", "data"),
        Output("ck-scheme-choice", "value"),
        Output("ck-provider", "forceColorScheme"),
        Output("ck-theme", "data"),
        Input("ck-scheme-choice", "value"),
        Input("ck-scheme", "data"),
    )

    # every tile's width once the page is drawn (the resize observer sends the changes)
    app.clientside_callback(
        MEASURE.replace("DELAY", str(frame.WIDTH_DELAY)),
        Output("ck-width", "data"),
        Input("ck-drawn", "data"),
        prevent_initial_call=True,
    )

    # the sidebar collapsed or open, per browser; the tiles' widths follow (WIDTH_SCRIPT)
    app.clientside_callback(
        SIDEBAR.replace("__FULL__", str(NAVBAR_WIDTH))
        .replace("__RAIL__", str(NAVBAR_RAIL))
        .replace("__BREAKPOINT__", NAVBAR_BREAKPOINT),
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
        state: dict | None,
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
                frame.width_step(widths.get(node_id))
                if isinstance(widths, dict)
                else None
            )
            now = frame.resolved(state, node_id, backends, width_px=width, theme=scheme)
            found.append(
                no_update if before and before.get("hash") == now["hash"] else now
            )
        return found

    def body(
        found: dict | None, state: dict, node_id: str, *, again: bool = False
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
            found_elements = results.get(key, compute)
        return render_elements(
            found_elements, node_id, renderers=elements, theme=scheme
        )

    @app.callback(
        Output(pattern("body", node=MATCH, key=""), "children"),
        Input(pattern("resolved", node=MATCH, key=""), "data"),
        State("ck-state", "data"),
    )
    def tile(found: dict | None, state: dict | None) -> list:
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
    def refresh(n: int | None, found: dict | None, state: dict | None) -> list:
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
    def tick(n: int | None, found: dict | None, state: dict | None) -> list:
        if not n or state is None or not found:
            return no_update
        return body(found, state, ctx.outputs_list["id"]["node"], again=True)

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-rev", "data", allow_duplicate=True),
        Input(pattern("control"), "value"),
        State("ck-state", "data"),
        State("ck-rev", "data"),
        prevent_initial_call=True,
    )
    def sync(_: list, state: dict | None, rev: int | None) -> tuple:
        if state is None:
            return no_update, no_update
        changed, moved = state, False
        for id_, raw in _triggered("control"):
            node_id, key = id_["node"], id_["key"]
            control = settings.settable(changed, node_id, backends).get(key)
            if control is None:
                logger.warning(
                    "a value of an undeclared key dropped: node=%s key=%s", node_id, key
                )
                continue
            value, _ = coerce_one(control, from_component(control, raw))
            # a control that is only being drawn holds the value in force: nothing to write
            if resolve(changed, node_id, backends)[0].get(key) == value:
                continue
            changed = set_values(changed, node_id, {key: value})
            node = index(changed)[node_id]
            if hook(node, backends) is not None:
                event = {"type": "change", "source": key, "data": value}
                after, notes = handle_event(changed, node_id, event, backends)
                _log(notes)
                # the hook changed more than this control: the drawn controls follow
                moved = moved or after != changed
                changed = after
        if changed is state:
            return no_update, no_update
        return changed, ((rev or 0) + 1) if moved else no_update

    # a figure's zoom or pan, in the browser: the drawing's own (autosize) and a redraw's
    # (none) are dropped there, so a figure costs no request until the user moves it
    app.clientside_callback(
        RELAYOUT,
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
        state, rev, live = args[-3:]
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
            _log(notes)
        live_out = held if held != live else no_update
        if changed == state:
            return no_update, no_update, live_out
        return changed, (rev or 0) + 1, live_out

    # an item of a view's own menu: an event of type "menu" for the tile's on_event
    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-rev", "data", allow_duplicate=True),
        Input(pattern("custom"), "n_clicks"),
        State("ck-state", "data"),
        State("ck-rev", "data"),
        prevent_initial_call=True,
    )
    def menu_item(_: list, state: dict | None, rev: int | None) -> tuple:
        clicked = [i for i, n in _triggered("custom") if n]
        if not clicked or state is None or clicked[0]["node"] not in index(state):
            return no_update, no_update
        event = {"type": "menu", "source": clicked[0]["key"], "data": None}
        changed, notes = handle_event(state, clicked[0]["node"], event, backends)
        _log(notes)
        if changed == state:
            return no_update, no_update
        return changed, (rev or 0) + 1

    @app.callback(
        Output(pattern("control"), "value"),
        Input("ck-rev", "data"),
        State("ck-state", "data"),
        State(pattern("control"), "value"),
        prevent_initial_call=True,
    )
    def follow(_: int, state: dict | None, drawn: list) -> list:
        outputs = ctx.outputs_list
        if state is None:
            return [no_update] * len(outputs)
        found = []
        for output, present in zip(outputs, drawn, strict=True):
            node_id, key = output["id"]["node"], output["id"]["key"]
            control = settings.settable(state, node_id, backends).get(key)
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
    def shown(state: dict | None, styles: list) -> list:
        outputs = ctx.outputs_list
        if state is None:
            return [no_update] * len(outputs)
        cache: dict[str, dict] = {}
        found = []
        for output, before in zip(outputs, styles, strict=True):
            node_id, key = output["id"]["node"], output["id"]["key"]
            if node_id not in cache:
                controls = list(settings.settable(state, node_id, backends).values())
                cache[node_id] = visible(controls, resolve(state, node_id, backends)[0])
            style = box_style(cache[node_id].get(key, True))
            found.append(no_update if style == before else style)
        return found

    @app.callback(
        Output(pattern("section"), "style"),
        Input("ck-state", "data"),
        State(pattern("section"), "style"),
    )
    def sections_shown(state: dict | None, styles: list) -> list:
        outputs = ctx.outputs_list
        if state is None:
            return [no_update] * len(outputs)
        nodes = index(state)
        found = []
        for output, before in zip(outputs, styles, strict=True):
            node_id, name = output["id"]["node"], output["id"]["key"]
            node = nodes.get(node_id)
            if node is None or name.startswith(settings.FROM):
                found.append(no_update)
                continue
            members = [
                c
                for c in own_controls(node, backends)
                if c.section == name and not c.hidden
            ]
            flags = visible(members, resolve(state, node_id, backends)[0])
            style = frame.section_style(not members or any(flags.values()))
            found.append(no_update if style == before else style)
        return found

    # where the settings open: the browser's choice, kept in ck-place (local)
    app.clientside_callback(
        PLACE,
        Output("ck-place", "data"),
        Output("ck-place-choice", "value"),
        Input("ck-place-choice", "value"),
        Input("ck-place", "data"),
    )

    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in PANEL),
        Output("ck-open", "data"),
        Input(pattern("menu", key="settings"), "n_clicks"),
        State("ck-state", "data"),
        State("ck-place", "data"),
        prevent_initial_call=True,
    )
    def open_settings(_: list, state: dict | None, place: str | None) -> tuple:
        clicked = [i for i, n in _triggered("menu") if n]
        node = (
            index(state).get(clicked[0]["node"])
            if clicked and state is not None
            else None
        )
        # a sidebar group's controls are in the sidebar: drawn twice, their ids would clash
        if node is None or node["id"] in left:
            return (no_update,) * (len(PANEL) + 1)
        return *panel(
            place,
            frame.title(node, backends),
            settings.body(state, node["id"], backends),
        ), node["id"]

    # the place switched while the settings are open: they move; closed (and on load),
    # the docked choice draws the rail
    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in PANEL),
        Input("ck-place", "data"),
        State("ck-open", "data"),
        State("ck-state", "data"),
        State("ck-drawer", "opened"),
        State("ck-appshell", "aside"),
        prevent_initial_call="initial_duplicate",
    )
    def move_settings(
        place: str | None,
        open_id: str | None,
        state: dict | None,
        drawer: bool | None,
        docked: dict | None,
    ) -> tuple:
        node = index(state).get(open_id) if state is not None and open_id else None
        if node is None or not is_open(drawer, docked):
            return closed(place)
        return panel(
            place,
            frame.title(node, backends),
            settings.body(state, node["id"], backends),
        )

    # the docked settings closed: a rail, which keeps the node to open again
    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in PANEL),
        Input("ck-aside-close", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_settings(n: int | None) -> tuple:
        if not n:
            return (no_update,) * len(PANEL)
        return closed("docked")

    # the rail's gear: the last node's settings again, else a hint
    @app.callback(
        *(Output(i, p, allow_duplicate=True) for i, p in PANEL),
        Input("ck-aside-open", "n_clicks"),
        State("ck-open", "data"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def reopen_settings(
        n: int | None, open_id: str | None, state: dict | None
    ) -> tuple:
        if not n:
            return (no_update,) * len(PANEL)
        node = index(state).get(open_id) if state is not None and open_id else None
        if node is None:
            hint = dmc.Text(
                "Click a tile's ⚙ to see its settings.", c="dimmed", size="sm"
            )
            return panel("docked", "Settings", [hint])
        return panel(
            "docked",
            frame.title(node, backends),
            settings.body(state, node["id"], backends),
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
    def own(_: list, state: dict | None, place: str | None) -> tuple:
        if state is None:
            return no_update, no_update, no_update
        changed, last = state, None
        for id_, checked in _triggered("own"):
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
        drawn = settings.body(changed, last, backends)
        return (
            (changed, no_update, drawn)
            if place == "docked"
            else (changed, drawn, no_update)
        )

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Input(pattern("layout"), "value"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def choose_layout(_: list, state: dict | None) -> object:
        if state is None:
            return no_update
        changed = state
        for id_, name in _triggered("layout"):
            if isinstance(name, str):
                changed = set_layout(changed, id_["node"], name, backends)
        return no_update if changed is state else changed

    @app.callback(
        Output("ck-download", "data"),
        Output("ck-notes", "children", allow_duplicate=True),
        Input(pattern("menu", key="download"), "n_clicks"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def download(_: list, state: dict | None) -> tuple:
        clicked = [i for i, n in _triggered("menu") if n]
        if not clicked or state is None:
            return no_update, no_update
        found = export.download(
            state,
            clicked[0]["node"],
            backends,
            renderers,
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
    def about(_: list, state: dict | None) -> tuple:
        clicked = [i for i, n in _triggered("menu") if n]
        node = (
            index(state).get(clicked[0]["node"])
            if clicked and state is not None
            else None
        )
        if node is None:
            return no_update, no_update, no_update
        return True, frame.title(node, backends), frame.about(node, backends)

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
        _: int, state: dict | None, pathname: str | None, href: str | None, follow: bool
    ) -> tuple:
        if state is None:
            return no_update, no_update, no_update
        page = current(state, pathname)
        query = encode_link(state, backends, page=page, follow_defaults=bool(follow))
        # pinned stays pinned: a link too long is refused, never written sparse instead
        if problem := too_long(query):
            return "", "", f"No link: {problem}. Save a preset instead."
        base = (href or "").split("?")[0].split("#")[0]
        return base + query, base + query, ""

    if report_dialog:
        _register_reports(app, backends, renderers, current, page_tiles, pages)
