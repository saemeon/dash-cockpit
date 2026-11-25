"""Saved formats: the link (``?s=``), the preset and the report recipe, JSON with an integer ``v``.

Every format is read by one tolerant reader with limits (``read_state``): what cannot be
read gives None or is dropped, with notes, and nothing raises. Writers pin the values
(every key a node declares that no ancestor declares, the keys a chain reads at a
group's default, and the backend version), so a
saved state reproduces after defaults change; a sparse link keeps only values that
differ from the defaults. A link token is the JSON in URL-safe base64, or, when that is
shorter, the JSON compressed (zlib) with the prefix ``z.``.
"""

import base64
import binascii
import json
import urllib.parse
import zlib
from collections.abc import Mapping

from dash_cockpit.core.backend import AREA, ID, Backend, is_span
from dash_cockpit.core.controls import MAX_STRING, coerce_one, default, json_problem
from dash_cockpit.core.state import (
    Node,
    State,
    chain,
    fallback_controls,
    is_pos,
    new_id,
    own_controls,
)

#: The version of every saved format written here.
VERSION = 1
#: The longest link token read (and written: a longer link is refused, never shortened).
MAX_TOKEN = 16_000
#: The longest JSON a compressed token may hold, in bytes (a guard against zip bombs).
MAX_JSON = 1_000_000
#: The prefix of a compressed token.
COMPRESSED = "z."
#: The most nodes a saved state holds.
MAX_NODES = 200
#: The longest title (and preset name) kept.
MAX_TITLE = 200
#: The largest integer value kept (by size): what a browser holds exactly.
MAX_INT = 2**53


# ---------------------------------------------------------------- writing


def _ancestor_controls(
    state: State, node: Node, backends: Mapping[str, Backend]
) -> dict:
    nodes, _ = chain(state, node["id"])
    found = {}
    for other in nodes[:-1]:
        if other.get("backend") == node.get("backend"):
            found.update({c.key: c for c in own_controls(other, backends)})
    return found


def _written(
    state: State, node: Node, backends: Mapping[str, Backend], *, sparse: bool
) -> Node:
    """Return a node as a pinned (or sparse) state writes it."""
    backend = backends.get(node.get("backend"))
    out: Node = {k: v for k, v in node.items() if k != "values"}  # type: ignore[assignment]
    stored = dict(node.get("values") or {})
    if backend is None:
        out["values"] = stored
        return out
    above = _ancestor_controls(state, node, backends)
    own = {c.key: c for c in own_controls(node, backends) if c.kind != "action"}
    values = {}
    for key, control in own.items():
        value, _ = coerce_one(control, stored.get(key))
        if key in above:
            if key in stored:
                values[key] = (
                    value  # an override of an inherited key: written where it is set
                )
        elif not sparse or value != default(control):
            values[key] = value
    nodes, _ = chain(state, node["id"])
    if not any(n.get("backend") == node.get("backend") for n in nodes[:-1]):
        # the first node of its backend in the chain also pins the keys that no group
        # of the chain declares, which it reads at a group's default (its descendants
        # read them from here)
        for control in fallback_controls(backend, {**above, **own}):
            value, _ = coerce_one(control, stored.get(control.key))
            if not sparse or value != default(control):
                values[control.key] = value
    for key, value in stored.items():
        if key in own or key in values:
            continue
        # a key set here that an ancestor declares ("Own"), or one this version does not know: kept
        values[key] = coerce_one(above[key], value)[0] if key in above else value
    out["values"] = values
    out["v"] = backend.version
    return out


def pin(state: State, backends: Mapping[str, Backend]) -> State:
    """Return the state with every node's values pinned: each key the node declares that no ancestor declares, with its value, and the backend version.

    The first node of its backend in a chain also pins the keys that no group of its
    chain declares, at the value it reads (a group's default).
    """
    return {
        **state,
        "nodes": [_written(state, n, backends, sparse=False) for n in state["nodes"]],
    }


def sparse(state: State, backends: Mapping[str, Backend]) -> State:
    """Return the state with only the values that differ from the defaults (and every key set over an inherited one)."""
    return {
        **state,
        "nodes": [_written(state, n, backends, sparse=True) for n in state["nodes"]],
    }


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def encode_token(obj: object, *, compress: bool | None = None) -> str:
    """Return an object as a link token: JSON (sorted keys, compact) in URL-safe base64 without padding, or compressed (zlib) with the prefix ``z.``.

    Parameters
    ----------
    obj
        The object to encode, JSON-plain.
    compress
        True: compressed; False: plain; None: the shorter of the two (plain on a tie).
    """
    text = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    plain = _b64(text) if compress is not True else None
    packed = (
        COMPRESSED + _b64(zlib.compress(text, 9)) if compress is not False else None
    )
    if plain is None or packed is None:
        return plain or packed
    return packed if len(packed) < len(plain) else plain


def encode_link(
    state: State,
    backends: Mapping[str, Backend],
    *,
    page: str | None = None,
    follow_defaults: bool = False,
) -> str:
    """Return the query of a link to a state (``?s=<token>``): pinned, or sparse with ``follow_defaults``; the token compressed when that is shorter.

    A token over ``MAX_TOKEN`` characters is written all the same, and refused by the
    reader: ``too_long`` tells.

    Parameters
    ----------
    state
        The state to link to.
    backends
        The backends, by id.
    page
        The page (a top-level group's id) the link opens; None: the first.
    follow_defaults
        Write only values that differ from the defaults, so the link follows them.
    """
    written = sparse(state, backends) if follow_defaults else pin(state, backends)
    link = {"v": VERSION, "nodes": written["nodes"]}
    if page:
        link["page"] = page
    if written.get("layout"):
        link["layout"] = written["layout"]
    return "?s=" + encode_token(link)


def too_long(query: str) -> str | None:
    """Return why a link's query (``?s=<token>``) cannot be read back because of its length, or None."""
    token = query.removeprefix("?s=")
    if len(token) <= MAX_TOKEN:
        return None
    return f"link too long ({len(token)} characters, at most {MAX_TOKEN})"


def write_preset(
    state: State,
    backends: Mapping[str, Backend],
    *,
    group: str,
    name: str,
    page: str | None = None,
    focus: str | None = None,
) -> dict:
    """Return a preset: a named, pinned state, and where it lands when loaded.

    Parameters
    ----------
    state
        The cockpit state.
    backends
        The backends, by id.
    group
        The preset's group (who sees it).
    name
        The preset's name in its group.
    page
        The page the app opens when the preset is loaded: its id or path. None: the
        page stays.
    focus
        The id of the tile the app scrolls to when the preset is loaded. None: none.
    """
    found = {
        "v": VERSION,
        "kind": "preset",
        "group": group,
        "name": name,
        "state": pin(state, backends),
    }
    # optional keys under v1 (decision H1): an older reader ignores them
    if page is not None:
        found["page"] = page.strip("/")
    if focus is not None:
        found["focus"] = focus
    return found


def write_recipe(
    state: State,
    backends: Mapping[str, Backend],
    order: list[str],
    *,
    title: str,
    created: str,
) -> dict:
    """Return a report recipe: the tiles of a report in order, with the pinned state they need."""
    return {
        "v": VERSION,
        "kind": "recipe",
        "title": title,
        "created": created,
        "order": list(order),
        "state": pin(state, backends),
    }


# ---------------------------------------------------------------- reading


def decode_token(token: str) -> tuple[object, list[str]]:
    """Return the object a link token holds (None if it cannot be read), and notes."""
    if not isinstance(token, str) or not token:
        return None, []
    if len(token) > MAX_TOKEN:
        return None, [f"link too long ({len(token)} characters, at most {MAX_TOKEN})"]
    packed = token.startswith(COMPRESSED)
    body = token.removeprefix(COMPRESSED) if packed else token
    try:
        data = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        if packed:
            inflate = zlib.decompressobj()
            data = inflate.decompress(data, MAX_JSON)
            if inflate.unconsumed_tail:
                return None, [f"link too large (over {MAX_JSON} bytes unpacked)"]
            if not inflate.eof:
                return None, ["link could not be read"]
        return json.loads(data.decode()), []
    except (binascii.Error, ValueError, UnicodeDecodeError, RecursionError, zlib.error):
        return None, ["link could not be read"]


def decode_link(search: str | None) -> tuple[State | None, str | None, list[str]]:
    """Return the state of a link's query (``?s=``), the page it opens and notes; None for no link or one that cannot be read."""
    try:
        token = urllib.parse.parse_qs((search or "").lstrip("?")).get("s", [""])[0]
    except (TypeError, ValueError):
        return None, None, ["link could not be read"]
    found, notes = decode_token(token)
    if found is None:
        return None, None, notes
    state, more = read_state(found)
    if state is None:
        return None, None, notes + more
    page = found.get("page") if isinstance(found.get("page"), str) else None
    return state, page, notes + more


def read_preset(obj: object) -> tuple[dict | None, list[str]]:
    """Return a preset's ``group``, ``name`` and ``state`` (read with limits), its ``page`` and ``focus`` when it names them, and notes; None if it cannot be read.

    A ``page`` that is no name (``ID``) or a ``focus`` that is no tile of the state is
    dropped with a note.
    """
    if (
        not isinstance(obj, dict)
        or obj.get("kind") != "preset"
        or obj.get("v") != VERSION
    ):
        return None, ["not a preset of a known version"]
    state, notes = read_state(obj.get("state"))
    if state is None:
        return None, notes
    preset = {
        "group": _text(obj.get("group")),
        "name": _text(obj.get("name")),
        "state": state,
    }
    page, focus = obj.get("page"), obj.get("focus")
    if page is not None:
        if isinstance(page, str) and ID.fullmatch(page):
            preset["page"] = page
        else:
            notes.append(
                f"preset: page {str(page)[:MAX_TITLE]!r} dropped, not a page id"
            )
    if focus is not None:
        tiles = {n["id"] for n in state["nodes"] if "view" in n}
        if isinstance(focus, str) and focus in tiles:
            preset["focus"] = focus
        else:
            notes.append(
                f"preset: focus {str(focus)[:MAX_TITLE]!r} dropped, no tile of it"
            )
    return preset, notes


def read_recipe(obj: object) -> tuple[dict | None, list[str]]:
    """Return a recipe's ``title``, ``created``, ``order`` (ids of the state's tiles) and ``state``, and notes; None if it cannot be read."""
    if (
        not isinstance(obj, dict)
        or obj.get("kind") != "recipe"
        or obj.get("v") != VERSION
    ):
        return None, ["not a recipe of a known version"]
    state, notes = read_state(obj.get("state"))
    if state is None:
        return None, notes
    ids = {n["id"] for n in state["nodes"]}
    order = obj.get("order") if isinstance(obj.get("order"), list) else []
    kept = [i for i in order if isinstance(i, str) and i in ids]
    if len(kept) < len(order):
        notes.append(f"recipe: {len(order) - len(kept)} unknown tiles dropped")
    recipe = {
        "title": _text(obj.get("title")),
        "created": _text(obj.get("created")),
        "order": kept,
        "state": state,
    }
    return recipe, notes


def _text(value: object) -> str:
    return value[:MAX_TITLE] if isinstance(value, str) else ""


def read_state(obj: object) -> tuple[State | None, list[str]]:
    """Return a state read with the limits of saved formats, and notes; None if it is not a state of a known version.

    - at most ``MAX_NODES`` nodes; a node without a backend, or with neither a view nor
      a group, is dropped;
    - an invalid or duplicate id is replaced (``<backend>-<n>``) and its layout entry
      dropped;
    - a tile's ``span`` kept when it is one of ``SPANS``, a group's ``layout`` and a
      tile's ``area`` when they are names (``AREA``), a tile's ``pos`` when it is a grid
      position (``is_pos``), else dropped;
    - titles at most ``MAX_TITLE`` characters; values JSON scalars or lists of them,
      strings at most ``MAX_STRING`` characters, integers at most ``MAX_INT`` by size,
      or objects and lists within the limits of a ``json`` control (others dropped);
      unknown keys kept;
    - ``backend``, ``view`` and ``group`` are kept as strings: they are looked up in the
      app's backends when used, never imported.
    """
    if (
        not isinstance(obj, dict)
        or obj.get("v") != VERSION
        or not isinstance(obj.get("nodes"), list)
    ):
        return None, ["not a saved state of a known version"]
    notes = []
    raw = obj["nodes"]
    if len(raw) > MAX_NODES:
        notes.append(f"only the first {MAX_NODES} of {len(raw)} nodes kept")
        raw = raw[:MAX_NODES]
    nodes: list[Node] = []
    renamed: set[str] = set()
    for item in raw:
        node, node_notes = _read_node(item)
        notes += node_notes
        if node is None:
            continue
        if node["id"] in {n["id"] for n in nodes} or not ID.match(node["id"]):
            if not ID.match(node["id"]):
                renamed.add(
                    node["id"]
                )  # a duplicate's layout entry stays with the first
            node["id"] = _free_id({"v": VERSION, "nodes": nodes}, node["backend"], raw)
            notes.append(f"a node's id replaced by {node['id']!r}")
        nodes.append(node)
    state: State = {"v": VERSION, "nodes": nodes}
    layout = _read_layout(obj.get("layout"), {n["id"] for n in nodes} - renamed)
    if layout:
        state["layout"] = layout
    return state, notes


def _free_id(state: State, backend: str, raw: list) -> str:
    taken = {
        "v": VERSION,
        "nodes": [
            *state["nodes"],
            *(
                {"id": r.get("id")}
                for r in raw
                if isinstance(r, dict) and isinstance(r.get("id"), str)
            ),
        ],
    }
    return new_id(taken, backend if ID.match(backend) else "node")  # type: ignore[arg-type]


def _read_node(item: object) -> tuple[Node | None, list[str]]:
    if not isinstance(item, dict):
        return None, ["a node that is not an object dropped"]
    backend = item.get("backend")
    if not isinstance(backend, str) or not ID.match(backend):
        return None, ["a node without a valid backend dropped"]
    node: Node = {
        "id": item["id"] if isinstance(item.get("id"), str) else "",
        "backend": backend,
        "values": {},
    }
    for key in ("view", "group"):
        if isinstance(item.get(key), str) and len(item[key]) <= 64:
            node[key] = item[key]  # type: ignore[literal-required]
    if ("view" in node) == ("group" in node):
        return None, [f"node {node['id'][:32]!r}: needs one view or one group, dropped"]
    if isinstance(item.get("parent"), str) and ID.match(item["parent"]):
        node["parent"] = item["parent"]
    if isinstance(item.get("title"), str):
        node["title"] = item["title"][:MAX_TITLE]
    if isinstance(item.get("v"), int) and not isinstance(item.get("v"), bool):
        node["v"] = item["v"]
    if is_span(item.get("span")):
        node["span"] = item["span"]
    for key in ("layout", "area"):
        if isinstance(item.get(key), str) and AREA.match(item[key]):
            node[key] = item[key]  # type: ignore[literal-required]
    if is_pos(item.get("pos")) and "view" in node:
        node["pos"] = list(item["pos"])
    values, notes = _read_values(item.get("values"), node["id"])
    node["values"] = values
    return node, notes


def _read_values(raw: object, node_id: str) -> tuple[dict, list[str]]:
    if not isinstance(raw, dict):
        return {}, ([] if raw is None else [f"node {node_id[:32]!r}: values dropped"])
    values, dropped = {}, []
    for key, value in raw.items():
        if isinstance(key, str) and len(key) <= 64 and _plain_value(value):
            values[key] = value
        else:
            dropped.append(str(key)[:32])
    notes = [f"node {node_id[:32]!r}: values {dropped} dropped"] if dropped else []
    return values, notes


def _plain_scalar(value: object) -> bool:
    if isinstance(value, str):
        return len(value) <= MAX_STRING
    if isinstance(value, int) and not isinstance(value, bool):
        return abs(value) <= MAX_INT
    return value is None or isinstance(value, bool | float)


def _plain_value(value: object) -> bool:
    if (
        isinstance(value, list)
        and len(value) <= MAX_NODES * 5
        and all(_plain_scalar(v) for v in value)
    ):
        return True
    if isinstance(value, dict | list):
        # a json control's value: an object or a list within its limits
        return json_problem(value) is None
    return _plain_scalar(value)


def _read_layout(raw: object, ids: set[str]) -> dict[str, list[int]]:
    if not isinstance(raw, dict):
        return {}
    return {
        key: list(box)
        for key, box in raw.items()
        if key in ids
        and isinstance(box, list)
        and len(box) == 4
        and all(isinstance(v, int) and not isinstance(v, bool) for v in box)
    }
