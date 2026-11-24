"""Drive the shell's callbacks as the browser does: posts to Dash's update endpoint (``/_dash-update-component``)."""

import copy
import importlib.util
import json
import sys
from pathlib import Path

from dash_cockpit.kit.ids import cid

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "random_walk"


def load_example(name: str) -> object:
    """Return a module of the example, imported by path (the example is not a package)."""
    sys.path.insert(0, str(EXAMPLE))
    try:
        spec = importlib.util.spec_from_file_location(
            f"random_walk_{name}", EXAMPLE / f"{name}.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(EXAMPLE))
    return module


def pid(id_: object) -> str:
    return (
        id_
        if isinstance(id_, str)
        else json.dumps(id_, sort_keys=True, separators=(",", ":"))
    )


def item(id_: object, name: str, value: object = None, *, out: bool = False) -> dict:
    return (
        {"id": id_, "property": name}
        if out
        else {"id": id_, "property": name, "value": value}
    )


def key_of(app: object, *fragments: str) -> str:
    found = [k for k in app.callback_map if all(f in k for f in fragments)]
    assert len(found) == 1, (fragments, found)
    return found[0]


def dispatch(
    app: object,
    key: str,
    inputs: list,
    state: list,
    outputs: object,
    changed: list[str],
) -> dict:
    """Return a callback's response by ``id`` ({} for no update)."""
    body = {
        "output": key,
        "outputs": outputs,
        "inputs": inputs,
        "state": state,
        "changedPropIds": changed,
    }
    response = app.server.test_client().post("/_dash-update-component", json=body)
    assert response.status_code in (200, 204), response.data[:500]
    return (
        response.get_json().get("response", {}) if response.status_code == 200 else {}
    )


def applied(held: object, data: object) -> object:
    """Return a store's data after a callback's output, as the browser holds it: a ``dash.Patch`` (its operations) applied to ``held``, anything else as it is."""
    if not (isinstance(data, dict) and "__dash_patch_update" in data):
        return data
    found = copy.deepcopy(held)
    for op in data["operations"]:
        *path, last = op["location"]
        target = found
        for step in path:
            target = target[step]
        if op["operation"] == "Assign":
            target[last] = op["params"]["value"]
        elif op["operation"] == "Delete":
            del target[last]
        else:
            raise NotImplementedError(op["operation"])
    return found


def to_json(component: object) -> object:
    return json.loads(json.dumps(component, default=lambda o: o.to_plotly_json()))


def ids_in(tree: object, role: str) -> list[dict]:
    """Return the ids of a role in a layout (components or their JSON), in order."""
    found = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            props = node.get("props", node)
            id_ = props.get("id")
            if isinstance(id_, dict) and id_.get("role") == role:
                found.append(id_)
            for value in props.values():
                if isinstance(value, list | dict):
                    walk(value)

    walk(to_json(tree))
    return found


class Browser:
    """The calls a browser makes, one method per callback."""

    def __init__(self, app: object) -> None:
        self.app = app

    def hydrate(self, search: str) -> dict:
        key = key_of(self.app, "..ck-state.data...ck-url.pathname")
        outputs = [
            item("ck-state", "data", out=True),
            item("ck-url", "pathname", out=True),
            item("ck-notes", "children", out=True),
        ]
        return dispatch(
            self.app,
            key,
            [item("ck-url", "search", search)],
            [item("ck-state", "data", None)],
            outputs,
            ["ck-url.search"],
        )

    def page(self, state: dict, pathname: str = "/", drawn: list | None = None) -> dict:
        key = key_of(self.app, "..ck-main.children")
        outputs = [
            item(i, p, out=True)
            for i, p in (
                ("ck-main", "children"),
                ("ck-navbar", "children"),
                ("ck-nav", "children"),
                ("ck-nav-rail", "children"),
                ("ck-drawn", "data"),
            )
        ]
        inputs = [item("ck-url", "pathname", pathname), item("ck-state", "data", state)]
        return dispatch(
            self.app,
            key,
            inputs,
            [item("ck-drawn", "data", drawn)],
            outputs,
            ["ck-state.data"],
        )

    def router(
        self,
        state: dict,
        held: dict[str, dict],
        live: str | None = None,
        widths: dict | None = None,
        changed: str = "ck-state.data",
        theme: str | None = None,
    ) -> dict[str, dict]:
        """Return the new ``resolved`` data by node, for the tiles present (``held``: node -> data; ``live``: the tile whose slider is held; ``widths``: ``ck-width``; ``theme``: ``ck-theme``)."""
        key = key_of(self.app, '"role":"resolved"')
        ids = [cid(n, "resolved") for n in held]
        inputs = [
            item("ck-state", "data", state),
            item("ck-live", "data", live),
            item("ck-width", "data", widths),
            item("ck-theme", "data", theme),
        ]
        response = dispatch(
            self.app, key, inputs, [[item(i, "data", held[i["node"]]) for i in ids]], [item(i, "data", out=True) for i in ids], [changed],
        )  # fmt: skip
        return {json.loads(k)["node"]: v["data"] for k, v in response.items()}

    def tile(self, state: dict, node: str, resolved: dict | None = None) -> list:
        """Return a tile's body: the tile callback's answer (its ``result``, which the browser shows in the body for the current hash)."""
        # the tile callback's own output (a refresh writes the result too, allow_duplicate: "@<hash>")
        key = next(
            k for k in self.app.callback_map if '"role":"result"' in k and "@" not in k
        )
        response = dispatch(
            self.app, key, [item(cid(node, "resolved"), "data", resolved)], [item("ck-state", "data", state)],
            item(cid(node, "result"), "data", out=True), [pid(cid(node, "resolved")) + ".data"],
        )  # fmt: skip
        found = response[pid(cid(node, "result"))]["data"]
        assert found["hash"] == (resolved or {}).get("hash")
        return found["body"]

    def sync(
        self, state: dict, present: list[tuple[dict, object]], changed: dict
    ) -> dict | None:
        key = self.by_input("control")
        inputs = [[item(i, "value", v) for i, v in present]]
        states = [item("ck-state", "data", state), item("ck-rev", "data", 0)]
        outputs = [item("ck-state", "data", out=True), item("ck-rev", "data", out=True)]
        response = dispatch(
            self.app, key, inputs, states, outputs, [pid(changed) + ".value"]
        )
        self.rev = response.get("ck-rev", {}).get("data")
        found = response.get("ck-state", {}).get("data")
        return applied(state, found) if found is not None else None

    def event(
        self,
        state: dict,
        figures: list[tuple[dict, object]],
        actions: list[tuple[dict, object]],
        changed: str,
    ) -> tuple[dict | None, int | None]:
        """Return the state and revision after a figure's click (``(id, clickData)``) or an action's click (``(id, n_clicks)``)."""
        state, rev, _ = self.events(state, changed, figures=figures, actions=actions)
        return state, rev

    def events(
        self, state: dict, changed: str | list[str], *, figures: list = (), actions: list = (), clicks: list = (), releases: list = (),
        drags: list = (), relayout: dict | None = None, live: str | None = None,
    ) -> tuple[dict | None, int | None, object]:  # fmt: skip
        """Return the state, revision and ``ck-live`` after the events callback (``{}`` for no update of ``ck-live``).

        Each list holds ``(id, value)`` of the components present: figures (clickData),
        actions (n_clicks), parts on click (n_clicks), on release (value), on drag
        (``(id, drag_value, value)``).
        """
        key = self.by_input("action")
        inputs = [
            [item(i, "clickData", v) for i, v in figures], [item(i, "selectedData", None) for i, _ in figures],
            [item(i, "n_clicks", v) for i, v in actions], [item(i, "n_clicks", v) for i, v in clicks],
            [item(i, "value", v) for i, v in releases], [item(i, "drag_value", d) for i, d, _ in drags],
            [item(i, "value", v) for i, _, v in drags], item("ck-relayout", "data", relayout),
        ]  # fmt: skip
        states = [
            item("ck-state", "data", state),
            item("ck-rev", "data", 0),
            item("ck-live", "data", live),
        ]
        outputs = [
            item("ck-state", "data", out=True),
            item("ck-rev", "data", out=True),
            item("ck-live", "data", out=True),
        ]
        response = dispatch(
            self.app,
            key,
            inputs,
            states,
            outputs,
            [changed] if isinstance(changed, str) else changed,
        )
        found = response.get("ck-state", {}).get("data")
        return (
            applied(state, found) if found is not None else None,
            response.get("ck-rev", {}).get("data"),
            response.get("ck-live", {"data": {}}).get("data"),
        )

    def follow(
        self, state: dict, drawn: list[tuple[dict, object]]
    ) -> dict[tuple[str, str], object]:
        """Return the new values of the drawn controls ``(id, value)`` after a revision, by ``(node, key)``."""
        key = self.by_input("rev")
        response = dispatch(
            self.app, key, [item("ck-rev", "data", 1)], [item("ck-state", "data", state), [item(i, "value", v) for i, v in drawn]],
            [item(i, "value", out=True) for i, _ in drawn], ["ck-rev.data"],
        )  # fmt: skip
        return {
            (json.loads(k)["node"], json.loads(k)["key"]): v["value"]
            for k, v in response.items()
        }

    def settings(
        self,
        state: dict,
        node: str,
        menus: list[str] | None = None,
        place: str | None = None,
    ) -> dict:
        """Return the response of the settings callback after a click on a node's Settings (``menus``: the nodes whose Settings are drawn; ``place``: ``ck-place``)."""
        from dash_cockpit.shell.panels import PANEL

        # open_settings: the one callback writing the drawer and ck-open
        key = next(
            k
            for k in self.app.callback_map
            if k.startswith("..ck-drawer.opened") and "ck-open.data" in k
        )
        ids = [cid(n, "menu", "settings") for n in (menus or [node])]
        # the tiles' settings buttons, then their menus' "Settings" (none clicked)
        inputs = [
            [item(m, "n_clicks", 1 if m["node"] == node else 0) for m in ids],
            [],
        ]
        outputs = [
            *(item(i, p, out=True) for i, p in PANEL),
            item("ck-open", "data", out=True),
        ]
        return dispatch(
            self.app,
            key,
            inputs,
            [item("ck-state", "data", state), item("ck-place", "data", place)],
            outputs,
            [pid(cid(node, "menu", "settings")) + ".n_clicks"],
        )

    def link(self, state: dict, pathname: str, *, follow: bool = False) -> str:
        """Return the link "Copy link" writes for a state shown at a path."""
        key = key_of(self.app, "..ck-copy.content")
        states = [
            item("ck-state", "data", state),
            item("ck-url", "pathname", pathname),
            item("ck-url", "href", "http://localhost:8050" + pathname),
            item("ck-sparse", "checked", follow),
        ]
        outputs = [
            item("ck-copy", "content", out=True),
            item("ck-link", "href", out=True),
            item("ck-notes", "children", out=True),
        ]
        return dispatch(
            self.app,
            key,
            [item("ck-copy", "n_clicks", 1)],
            states,
            outputs,
            ["ck-copy.n_clicks"],
        )["ck-copy"]["content"]

    def by_input(self, role: str, key: str = "") -> str:
        found = [
            k
            for k, v in self.app.callback_map.items()
            if any(
                (f'"role":"{role}"' in i["id"] or i["id"] == f"ck-{role}")
                and (not key or f'"key":"{key}"' in i["id"])
                for i in v["inputs"]
            )
        ]
        assert len(found) == 1, (role, key, found)
        return found[0]
