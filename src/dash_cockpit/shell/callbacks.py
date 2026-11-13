"""The shell's callbacks, a fixed set registered at build; every one reads the state store ``ck-state``.

1. hydrate: the link (``?s=``) or the start state into the store, once, on load;
2. page: the main area, navbar and page links, redrawn only when the page's nodes change;
3. router: each tile's ``resolved`` store, updated only where its hash changed;
4. tile (``MATCH``): a tile's body from ``run_node``, one request per changed tile;
5. sync: a control's change into the node it belongs to, then its ``on_event``
   (``"change"``);
6. events: a figure's click or selection, an action button: the node's ``on_event``,
   its changes written into the nearest declaring node; follow: after a change made
   elsewhere than in a control (``ck-rev``), the drawn controls take the stored values;
   shown: each control's box shown while its ``when`` holds, each section while one of
   its controls is;
7. settings: the drawer with a node's controls; own: an "Own" switch copies or drops a key;
8. download: a tile's export, server-side;
9. link: the pinned (or sparse) link into the clipboard; one too long is refused with a
   note;
10. report (with dash-reportbuilder): the dialog opened with every tile, the page's
    checked; its "Download" builds the report server-side.
"""

import json
import logging
from collections.abc import Callable, Mapping

from dash import MATCH, Dash, Input, Output, State, ctx, no_update

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.controls import coerce_one, visible
from dash_cockpit.core.saved import decode_link, encode_link, too_long
from dash_cockpit.core.state import State as CockpitState
from dash_cockpit.core.state import (
    handle_event,
    hook,
    index,
    inherited,
    own_controls,
    pages,
    resolve,
    run_node,
    set_values,
)
from dash_cockpit.kit.components import box_style, from_component, to_component
from dash_cockpit.kit.ids import pattern
from dash_cockpit.kit.renderers import RENDERERS, render_elements
from dash_cockpit.shell import export, frame, reports, settings

logger = logging.getLogger("dash_cockpit")


def _triggered(kind: str) -> list[tuple[dict, object]]:
    """Return ``(id, value)`` of each triggered pattern input of a role, read from the inputs."""
    ids = [i for i in ctx.triggered_prop_ids.values() if isinstance(i, dict) and i.get("role") == kind]
    values = {json.dumps(item["id"], sort_keys=True): item.get("value") for group in ctx.inputs_list for item in (group if isinstance(group, list) else [group])}
    return [(i, values.get(json.dumps(dict(i), sort_keys=True))) for i in ids]


def _log(notes: list[str]) -> None:
    for note in notes:
        logger.warning("write-back: %s", note)


def _register_reports(app: Dash, backends: Mapping[str, Backend], renderers: export.Renderers) -> None:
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
        page = frame.page_of(state, pathname)
        node = index(state).get(page) if page else None
        title = frame.title(node, backends) if node else "Report"
        return True, reports.checkboxes(state, backends), reports.page_tiles(state, page), title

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
    def build_report(n: int | None, state: dict | None, chosen: list | None, fmt: str | None, title: str | None) -> tuple:
        if not n or state is None or not fmt:
            return no_update, no_update, no_update
        found, note_ = reports.download(state, chosen or [], fmt, (title or "")[:200], backends, renderers)
        return (found if found is not None else no_update), note_, found is None


def register(
    app: Dash,
    backends: Mapping[str, Backend],
    start: CockpitState,
    *,
    renderers: export.Renderers,
    elements: Mapping[str, Callable] = RENDERERS,
    report_dialog: bool = False,
) -> None:
    """Register the shell's callbacks on an app whose layout is ``shell.app.layout`` (with the report dialog if ``report_dialog``).

    Parameters
    ----------
    elements
        The renderer of each element kind (``kit.renderers.with_kinds``).
    """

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
        known = [p["id"] for p in pages(found)]
        path = "/" + page if page in known else no_update
        return found, path, ("Link: " + "; ".join(notes)) if notes else ""

    @app.callback(
        Output("ck-main", "children"),
        Output("ck-navbar", "children"),
        Output("ck-nav", "children"),
        Output("ck-drawn", "data"),
        Input("ck-url", "pathname"),
        Input("ck-state", "data"),
        State("ck-drawn", "data"),
    )
    def page(pathname: str | None, state: dict | None, drawn: list | None) -> tuple:
        if state is None:
            return no_update, no_update, no_update, no_update
        current = frame.page_of(state, pathname)
        drawn_ids = frame.on_page(state, current)
        signature = [current, drawn_ids, [p["id"] for p in pages(state)], frame.spans(state, drawn_ids, backends)]
        if signature == drawn:
            return no_update, no_update, no_update, no_update
        navbar = frame.controls_panel(state, current, backends) if current else []
        return frame.main(state, current, backends), navbar, frame.nav(state, current, backends), signature

    @app.callback(
        Output(pattern("resolved", key=""), "data"),
        Input("ck-state", "data"),
        State(pattern("resolved", key=""), "data"),
    )
    def router(state: dict | None, held: list) -> list:
        outputs = ctx.outputs_list
        if state is None:
            return [no_update] * len(outputs)
        nodes = index(state)
        found = []
        for output, before in zip(outputs, held, strict=True):
            node_id = output["id"]["node"]
            if node_id not in nodes:
                found.append(no_update)
                continue
            now = frame.resolved(state, node_id, backends)
            found.append(no_update if before and before.get("hash") == now["hash"] else now)
        return found

    @app.callback(
        Output(pattern("body", node=MATCH, key=""), "children"),
        Input(pattern("resolved", node=MATCH, key=""), "data"),
        State("ck-state", "data"),
    )
    def tile(_: dict | None, state: dict | None) -> list:
        node_id = ctx.outputs_list["id"]["node"]
        if state is None:
            return no_update
        return render_elements(run_node(state, node_id, backends), node_id, renderers=elements)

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
                logger.warning("a value of an undeclared key dropped: node=%s key=%s", node_id, key)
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

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-rev", "data", allow_duplicate=True),
        Input(pattern("el"), "clickData"),
        Input(pattern("el"), "selectedData"),
        Input(pattern("action"), "n_clicks"),
        State("ck-state", "data"),
        State("ck-rev", "data"),
        prevent_initial_call=True,
    )
    def events(_: list, __: list, ___: list, state: dict | None, rev: int | None) -> tuple:
        if state is None:
            return no_update, no_update
        changed = state
        kinds = {"clickData": "click", "selectedData": "select", "n_clicks": "action"}
        for prop_id, id_ in ctx.triggered_prop_ids.items():
            value = next((t["value"] for t in ctx.triggered if t["prop_id"] == prop_id), None)
            if not isinstance(id_, dict) or not value or id_["node"] not in index(changed):
                continue
            kind = kinds[prop_id.rsplit(".", 1)[-1]]
            event = {"type": kind, "source": id_["key"], "data": value}
            changed, notes = handle_event(changed, id_["node"], event, backends)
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
            members = [c for c in own_controls(node, backends) if c.section == name]
            flags = visible(members, resolve(state, node_id, backends)[0])
            style = frame.section_style(not members or any(flags.values()))
            found.append(no_update if style == before else style)
        return found

    @app.callback(
        Output("ck-drawer", "opened"),
        Output("ck-drawer", "title"),
        Output("ck-drawer-body", "children"),
        Output("ck-open", "data"),
        Input(pattern("menu", key="settings"), "n_clicks"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def open_settings(_: list, state: dict | None) -> tuple:
        clicked = [i for i, n in _triggered("menu") if n]
        if not clicked or state is None:
            return no_update, no_update, no_update, no_update
        node_id = clicked[0]["node"]
        node = index(state).get(node_id)
        if node is None:
            return no_update, no_update, no_update, no_update
        return True, frame.title(node, backends), settings.body(state, node_id, backends), node_id

    @app.callback(
        Output("ck-state", "data", allow_duplicate=True),
        Output("ck-drawer-body", "children", allow_duplicate=True),
        Input(pattern("own"), "checked"),
        State("ck-state", "data"),
        prevent_initial_call=True,
    )
    def own(_: list, state: dict | None) -> tuple:
        if state is None:
            return no_update, no_update
        changed, last = state, None
        for id_, checked in _triggered("own"):
            node_id, key = id_["node"], id_["key"]
            node = index(changed).get(node_id)
            if node is None or key not in {c.key for c in inherited(changed, node_id, backends)}:
                continue
            held = key in (node.get("values") or {})
            if bool(checked) == held:
                continue
            value = resolve(changed, node_id, backends)[0].get(key) if checked else None
            changed, last = set_values(changed, node_id, {key: value}), node_id
        if last is None:
            return no_update, no_update
        return changed, settings.body(changed, last, backends)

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
        found = export.download(state, clicked[0]["node"], backends, renderers)
        if found is None:
            return no_update, "Nothing to download for this tile."
        return found, ""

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
    def link(_: int, state: dict | None, pathname: str | None, href: str | None, follow: bool) -> tuple:
        if state is None:
            return no_update, no_update, no_update
        page = frame.page_of(state, pathname)
        query = encode_link(state, backends, page=page, follow_defaults=bool(follow))
        # pinned stays pinned: a link too long is refused, never written sparse instead
        if problem := too_long(query):
            return "", "", f"No link: {problem}. Save a preset instead."
        base = (href or "").split("?")[0].split("#")[0]
        return base + query, base + query, ""

    if report_dialog:
        _register_reports(app, backends, renderers)
