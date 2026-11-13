"""Drive the shell's callbacks as the browser does: posts to Dash's update endpoint (``/_dash-update-component``)."""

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
        spec = importlib.util.spec_from_file_location(f"random_walk_{name}", EXAMPLE / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(EXAMPLE))
    return module


def pid(id_: object) -> str:
    return id_ if isinstance(id_, str) else json.dumps(id_, sort_keys=True, separators=(",", ":"))


def item(id_: object, name: str, value: object = None, *, out: bool = False) -> dict:
    return {"id": id_, "property": name} if out else {"id": id_, "property": name, "value": value}


def key_of(app: object, *fragments: str) -> str:
    found = [k for k in app.callback_map if all(f in k for f in fragments)]
    assert len(found) == 1, (fragments, found)
    return found[0]


def dispatch(app: object, key: str, inputs: list, state: list, outputs: object, changed: list[str]) -> dict:
    """Return a callback's response by ``id`` ({} for no update)."""
    body = {"output": key, "outputs": outputs, "inputs": inputs, "state": state, "changedPropIds": changed}
    response = app.server.test_client().post("/_dash-update-component", json=body)
    assert response.status_code in (200, 204), response.data[:500]
    return response.get_json().get("response", {}) if response.status_code == 200 else {}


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
        outputs = [item("ck-state", "data", out=True), item("ck-url", "pathname", out=True), item("ck-notes", "children", out=True)]
        return dispatch(self.app, key, [item("ck-url", "search", search)], [item("ck-state", "data", None)], outputs, ["ck-url.search"])

    def page(self, state: dict, pathname: str = "/", drawn: list | None = None) -> dict:
        key = key_of(self.app, "..ck-main.children")
        outputs = [item(i, p, out=True) for i, p in (("ck-main", "children"), ("ck-navbar", "children"), ("ck-nav", "children"), ("ck-drawn", "data"))]
        inputs = [item("ck-url", "pathname", pathname), item("ck-state", "data", state)]
        return dispatch(self.app, key, inputs, [item("ck-drawn", "data", drawn)], outputs, ["ck-state.data"])

    def router(self, state: dict, held: dict[str, dict]) -> dict[str, dict]:
        """Return the new ``resolved`` data by node, for the tiles present (``held``: node -> data)."""
        key = key_of(self.app, '"role":"resolved"')
        ids = [cid(n, "resolved") for n in held]
        response = dispatch(
            self.app, key, [item("ck-state", "data", state)], [[item(i, "data", held[i["node"]]) for i in ids]],
            [item(i, "data", out=True) for i in ids], ["ck-state.data"],
        )  # fmt: skip
        return {json.loads(k)["node"]: v["data"] for k, v in response.items()}

    def tile(self, state: dict, node: str, resolved: dict | None = None) -> list:
        key = key_of(self.app, '"role":"body"')
        response = dispatch(
            self.app, key, [item(cid(node, "resolved"), "data", resolved)], [item("ck-state", "data", state)],
            item(cid(node, "body"), "children", out=True), [pid(cid(node, "resolved")) + ".data"],
        )  # fmt: skip
        return response[pid(cid(node, "body"))]["children"]

    def sync(self, state: dict, present: list[tuple[dict, object]], changed: dict) -> dict | None:
        key = self.by_input("control")
        inputs = [[item(i, "value", v) for i, v in present]]
        response = dispatch(self.app, key, inputs, [item("ck-state", "data", state)], item("ck-state", "data", out=True), [pid(changed) + ".value"])
        return response.get("ck-state", {}).get("data")

    def by_input(self, role: str, key: str = "") -> str:
        found = [k for k, v in self.app.callback_map.items() if any(f'"role":"{role}"' in i["id"] and (not key or f'"key":"{key}"' in i["id"]) for i in v["inputs"])]
        assert len(found) == 1, (role, key, found)
        return found[0]
