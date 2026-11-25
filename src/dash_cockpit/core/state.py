"""The state: a flat list of nodes (tiles and groups), each with its own values and an optional parent.

A tile's values in force (``resolve``) are its own over those of the groups it sits in,
nearest first, coerced against the controls the chain declares. ``run_node`` is the one
path from a node to its elements, for the screen, downloads and reports.
"""

import copy
import logging
import time
import traceback
from collections.abc import Mapping
from typing import TypedDict, cast

from dash_cockpit.core.backend import (
    AREA,
    ID,
    Backend,
    Event,
    Values,
    group_controls,
    is_span,
    read_values,
)
from dash_cockpit.core.controls import Control, coerce, coerce_one
from dash_cockpit.core.elements import Element, note
from dash_cockpit.core.shared import Memo, digest
from dash_cockpit.core.theme import theme as theme_of

logger = logging.getLogger("dash_cockpit")

#: The longest chain of parents followed; deeper ones are cut.
MAX_DEPTH = 8
#: The largest coordinate or size of a tile's grid position (``pos``).
MAX_POS = 1000
#: The keys of the deployment a view's context may carry: the signed-in user, the
#: viewer's language, the request's id.
DEPLOYMENT = ("user", "locale", "request_id")


class _NodeRequired(TypedDict):
    id: str
    backend: str
    values: Values


class Node(_NodeRequired, total=False):
    """One entry of the state.

    - ``id``: assigned once (``new_id``), never derived from values;
    - ``backend``; ``view`` (a tile) or ``group`` (a group node);
    - ``parent``: a group node's id, or absent: shares nothing;
    - ``values``: only the keys set at this node;
    - ``title``; ``v``: the backend version the values were written under;
    - ``span``: a tile's width, over its view's (``SPANS``);
    - ``layout``: a group node's layout template, by name (its group's ``layouts``);
    - ``area``: a tile's area in its group's template, over its view's;
    - ``pos``: a tile's place in a layout grid, ``[x, y, w, h]`` in the grid's cells
      (``is_pos``); used only by the optional grid (``dash_cockpit.grid``).
    """

    view: str
    group: str
    parent: str | None
    title: str
    v: int
    span: int | str
    layout: str
    area: str
    pos: list[int]


class _StateRequired(TypedDict):
    v: int
    nodes: list[Node]


class State(_StateRequired, total=False):
    """The nodes in reading order, and grid positions (node id -> ``[x, y, w, h]``) when a grid is used."""

    layout: dict[str, list[int]]


def is_pos(value: object) -> bool:
    """Return whether a value is a grid position: four integers ``[x, y, w, h]``, ``x`` and ``y`` at least 0, ``w`` and ``h`` at least 1, none over ``MAX_POS``."""
    if (
        not isinstance(value, list)
        or len(value) != 4
        or not all(isinstance(v, int) and not isinstance(v, bool) for v in value)
    ):
        return False
    x, y, w, h = value
    return (
        0 <= x <= MAX_POS
        and 0 <= y <= MAX_POS
        and 1 <= w <= MAX_POS
        and 1 <= h <= MAX_POS
    )


def index(state: State) -> dict[str, Node]:
    """Return the nodes by id."""
    return {n["id"]: n for n in state.get("nodes", [])}


def is_group(node: Mapping) -> bool:
    """Return whether a node is a group node (else a tile)."""
    return "group" in node and "view" not in node


def chain(state: State, node_id: str) -> tuple[list[Node], list[str]]:
    """Return the node's chain, root first and the node last, and notes.

    A missing parent, a parent that is not a group, a cycle or a depth over
    ``MAX_DEPTH`` cuts the chain, with a note.
    """
    nodes = index(state)
    if node_id not in nodes:
        return [], [f"no node {node_id!r}"]
    found, notes, seen = [nodes[node_id]], [], {node_id}
    parent = nodes[node_id].get("parent")
    while parent:
        if parent in seen:
            notes.append(f"{node_id}: a cycle at {parent!r} cut")
            break
        if len(found) > MAX_DEPTH:
            notes.append(f"{node_id}: groups nested deeper than {MAX_DEPTH} cut")
            break
        if parent not in nodes:
            notes.append(f"{node_id}: parent {parent!r} not found")
            break
        if not is_group(nodes[parent]):
            notes.append(f"{node_id}: parent {parent!r} is not a group")
            break
        seen.add(parent)
        found.append(nodes[parent])
        parent = nodes[parent].get("parent")
    return found[::-1], notes


def own_controls(node: Mapping, backends: Mapping[str, Backend]) -> list[Control]:
    """Return the controls a node declares itself: its view's, or its group's (none if unknown)."""
    backend = backends.get(node.get("backend"))
    if backend is None:
        return []
    if is_group(node):
        group = backend.groups.get(node.get("group"))
        return list(group.controls) if group else []
    view = backend.views.get(node.get("view"))
    return list(view.controls) if view else []


def folded_sections(
    state: State, node_id: str, backends: Mapping[str, Backend], *, above: bool = False
) -> frozenset[str]:
    """Return the names of the sections that start folded: those of a node's own controls (its view's or group's ``folded``), or, with ``above``, those of the groups above it."""
    nodes, _ = _chain_of_backend(state, node_id)
    found: set[str] = set()
    for node in nodes[:-1] if above else nodes[-1:]:
        backend = backends.get(node.get("backend"))
        if backend is None:
            continue
        part = (
            backend.groups.get(node.get("group"))
            if is_group(node)
            else backend.views.get(node.get("view"))
        )
        found.update(part.folded if part else ())
    return frozenset(found)


def _chain_of_backend(state: State, node_id: str) -> tuple[list[Node], list[str]]:
    """Return the chain without the nodes of another backend than the node's, and notes."""
    nodes, notes = chain(state, node_id)
    if not nodes:
        return [], notes
    backend = nodes[-1].get("backend")
    kept = []
    for node in nodes:
        if node.get("backend") == backend:
            kept.append(node)
        else:
            notes.append(
                f"{node_id}: group {node['id']!r} is of another backend, skipped"
            )
    return kept, notes


def declared(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> tuple[dict[str, Control], list[str]]:
    """Return the controls in force at a node by key (the chain's groups', then its own; nearest wins), and notes.

    A node of another backend in the chain is skipped with a note.
    """
    nodes, notes = _chain_of_backend(state, node_id)
    found: dict[str, Control] = {}
    for node in nodes:
        found.update({c.key: c for c in own_controls(node, backends)})
    return found, notes


def span(node: Mapping, backends: Mapping[str, Backend]) -> int | str:
    """Return a tile's width in the grid's columns: the node's ``span``, else its view's, else 1."""
    if is_span(node.get("span")):
        return node["span"]
    backend = backends.get(node.get("backend"))
    view = (
        backend.views.get(node.get("view")) if backend and not is_group(node) else None
    )
    return view.span if view is not None else 1


def area(node: Mapping, backends: Mapping[str, Backend]) -> str:
    """Return a tile's area in its group's layout template: the node's ``area``, else its view's, else the view's key."""
    if isinstance(node.get("area"), str) and AREA.match(node["area"]):
        return node["area"]
    backend = backends.get(node.get("backend"))
    view = (
        backend.views.get(node.get("view")) if backend and not is_group(node) else None
    )
    return (view.area if view is not None else None) or str(node.get("view") or "")


def template(
    node: Mapping, backends: Mapping[str, Backend]
) -> tuple[str, tuple[tuple[str, ...], ...]] | None:
    """Return a group node's layout template as ``(name, rows)``: the node's ``layout`` if its group declares it, else the group's first; None without one."""
    backend = backends.get(node.get("backend"))
    group = (
        backend.groups.get(node.get("group")) if backend and is_group(node) else None
    )
    if group is None or not group.layouts:
        return None
    name = (
        node.get("layout")
        if node.get("layout") in group.layouts
        else next(iter(group.layouts))
    )
    return name, group.layouts[name]


def set_layout(
    state: State, node_id: str, name: str, backends: Mapping[str, Backend]
) -> State:
    """Return the state with a group node's layout template chosen (unchanged if its group declares no template of that name)."""
    node = index(state).get(node_id)
    backend = backends.get(node.get("backend")) if node else None
    group = (
        backend.groups.get(node.get("group")) if backend and is_group(node) else None
    )
    if group is None or name not in group.layouts or node.get("layout") == name:
        return state
    new = copy.deepcopy(state)
    index(new)[node_id]["layout"] = name
    return new


def ownable(node: Mapping, backends: Mapping[str, Backend]) -> frozenset[str] | None:
    """Return the inherited keys a tile may own (its view's ``ownable``); None: every one (a group node, or a view without ``ownable``)."""
    backend = backends.get(node.get("backend"))
    if backend is None or is_group(node):
        return None
    view = backend.views.get(node.get("view"))
    return None if view is None or view.ownable is None else frozenset(view.ownable)


def inherited(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> list[Control]:
    """Return the controls a node inherits from the groups above it (each key once, nearest) that it may set itself ("Own"): a tile only those its view's ``ownable`` names; none ``hidden``."""
    return [c for c in _inherited(state, node_id, backends) if not c.hidden]


def _inherited(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> list[Control]:
    """Return the inherited controls a node may hold a value of, hidden ones too."""
    nodes, _ = _chain_of_backend(state, node_id)
    if not nodes:
        return []
    found: dict[str, Control] = {}
    for node in nodes[:-1]:
        found.update({c.key: c for c in own_controls(node, backends)})
    own = {c.key for c in own_controls(nodes[-1], backends)}
    allowed = ownable(nodes[-1], backends)
    # an action holds no value: nothing to own
    return [
        c
        for k, c in found.items()
        if k not in own and c.kind != "action" and (allowed is None or k in allowed)
    ]


def resolve(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> tuple[Values, list[str]]:
    """Return a node's values in force and notes.

    The chain's values are merged root first (the nearest node wins), then coerced
    against the declared controls: undeclared keys never reach a view. A key that a
    group of the backend declares but no group in the chain does takes the value a
    node of the chain holds (a pinned link writes it), else that group control's
    default. A node written under another version of its backend (``v``) gets a note.
    """
    nodes, notes = _chain_of_backend(state, node_id)
    if not nodes:
        return {}, notes
    backend = backends.get(nodes[-1].get("backend"))
    if backend is None:
        return {}, [*notes, f"{node_id}: unknown backend {nodes[-1].get('backend')!r}"]
    controls: dict[str, Control] = {}
    merged: dict[str, object] = {}
    for node in nodes:
        controls.update({c.key: c for c in own_controls(node, backends)})
        values = node.get("values")
        merged.update(values if isinstance(values, Mapping) else {})
    coerced, coerce_notes = coerce(list(controls.values()), merged)
    # a key no group of the chain declares: a value pinned in the chain, else the default
    fallback, fallback_notes = coerce(fallback_controls(backend, controls), merged)
    versions = [
        f"{n['id']}: written under version {n['v']} of {backend.title}, now version {backend.version}"
        for n in nodes
        if isinstance(n.get("v"), int)
        and not isinstance(n["v"], bool)
        and n["v"] != backend.version
    ]
    return {**fallback, **coerced}, notes + versions + coerce_notes + fallback_notes


def fallback_controls(
    backend: Backend, declared: Mapping[str, object]
) -> list[Control]:
    """Return the backend's group controls whose keys are not in ``declared``: those a node reads at their default unless its chain pins a value."""
    return [c for k, c in group_controls(backend).items() if k not in declared]


def prepared_group(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> Node | None:
    """Return the nearest group node of a tile's chain whose group has a ``prepare`` (the tile's shared step), or None."""
    nodes, _ = _chain_of_backend(state, node_id)
    backend = backends.get(nodes[-1].get("backend")) if nodes else None
    if backend is None:
        return None
    for node in reversed(nodes[:-1]):
        group = backend.groups.get(node.get("group"))
        if group is not None and group.prepare is not None:
            return node
    return None


def shared_key(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> tuple | None:
    """Return the key of a tile's shared step: its group node's backend, version, kind and id and a hash of the values its ``prepare`` reads; None without one."""
    group = prepared_group(state, node_id, backends)
    if group is None:
        return None
    backend = backends[group["backend"]]
    values, _ = resolve(state, group["id"], backends)
    return _key(backend, group, read_values(backend.groups[group["group"]], values))


def _key(backend: Backend, group: Mapping, values: Values) -> tuple:
    return (
        backend.id,
        backend.version,
        group.get("group"),
        group["id"],
        digest(values),
    )


def prepare(
    state: State,
    group_id: str,
    backends: Mapping[str, Backend],
    *,
    memo: Memo | None = None,
) -> tuple[bool, object]:
    """Return whether a group node's shared step succeeded, and its result: ``prepare(values, {"node": id})`` with the group's values in force (those its ``reads`` names).

    The result is kept by group node and the values it reads: a change of a key the
    group does not read prepares nothing.

    Never raises: a ``prepare`` that raises gives ``(False, traceback text)`` and its
    traceback goes to the log; the failure is not kept, so the next call prepares again. A wait for
    another thread's ``prepare`` longer than the memo's ``timeout`` gives
    ``(False, None)`` and a log line.

    Parameters
    ----------
    state
        The cockpit state.
    group_id
        The id of the group node.
    backends
        The backends, by id.
    memo
        Where results are kept, by group node and values (shared by threads: computed
        once, the others wait); None: computed now, kept nowhere.
    """
    node = index(state).get(group_id)
    backend = backends.get(node.get("backend")) if node else None
    group = (
        backend.groups.get(node.get("group")) if backend and is_group(node) else None
    )
    if node is None or backend is None or group is None or group.prepare is None:
        return False, None
    values = read_values(group, resolve(state, group_id, backends)[0])
    # bound here: the closure below does not keep the checks above
    run, backend_id, group_name = group.prepare, backend.id, node.get("group")

    def compute() -> tuple[bool, object]:
        try:
            return True, run(values, {"node": group_id})
        except Exception:
            logger.exception(
                "prepare failed: node=%s backend=%s group=%s time=%s",
                group_id,
                backend_id,
                group_name,
                time.strftime("%Y-%m-%dT%H:%M:%S"),
            )
            return False, traceback.format_exc()

    if memo is None:
        return compute()
    try:
        found = memo.get(
            _key(backend, node, values),
            compute,
            keep=lambda result: bool(cast("tuple[bool, object]", result)[0]),
        )
        return cast("tuple[bool, object]", found)
    except TimeoutError:
        logger.error(
            "prepare still running after %s s: node=%s backend=%s group=%s",
            memo.timeout,
            group_id,
            backend_id,
            group_name,
        )
        return False, None


def _ref_holder(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> tuple[Node | None, Control | None]:
    """Return the nearest group node of a node's chain (itself included) whose group declares a ``ref`` control, and that control; ``(None, None)`` without one."""
    nodes, _ = _chain_of_backend(state, node_id)
    for node in reversed(nodes):
        if is_group(node):
            found = [c for c in own_controls(node, backends) if c.kind == "ref"]
            if found:
                return node, found[0]
    return None, None


def ref_choices(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> list[Node]:
    """Return the group nodes a node's reference may name: those of the same backend and group as the group that declares the ``ref`` control, other than the nodes of its own chain, in reading order."""
    holder, _ = _ref_holder(state, node_id, backends)
    if holder is None:
        return []
    own = {n["id"] for n in chain(state, node_id)[0]}
    return [
        n
        for n in state["nodes"]
        if is_group(n)
        and n.get("backend") == holder.get("backend")
        and n.get("group") == holder.get("group")
        and n["id"] not in own
    ]


def _virtual(state: State, node_id: str, target: str) -> tuple[State, str]:
    """Return the state with a copy of the node placed under ``target``, and the copy's id (never a valid node id, so never another node's)."""
    node = index(state)[node_id]
    copy_id = "ref:" + node_id
    placed: Node = {**node, "id": copy_id, "parent": target}  # type: ignore[typeddict-item]
    return {**state, "nodes": [*state["nodes"], placed]}, copy_id


def reference(
    state: State,
    node_id: str,
    backends: Mapping[str, Backend],
    *,
    memo: Memo | None = None,
    prepared: bool = True,
) -> tuple[dict | None, list[str]]:
    """Return a tile's reference, ``{"node", "values", "shared"}``, or None, and notes.

    The reference is the value of the ``ref`` control in force: the id of a group node
    of the same backend and group as the group that declares it, not of the tile's own
    chain. Its values are the tile's resolved as if it sat under the reference node:
    the reference's chain, then the tile's own values (its view's keys and those it
    owns) on top, so only the group values differ. ``shared`` is the result of the
    reference chain's nearest ``prepare`` (None without one). One level: the
    reference's own reference is not followed. A reference that names no such node
    gives None and a note.

    Parameters
    ----------
    state
        The cockpit state.
    node_id
        The id of the tile.
    backends
        The backends, by id.
    memo
        Where shared steps are kept (``prepare``).
    prepared
        False: ``shared`` is not computed (None).
    """
    holder, control = _ref_holder(state, node_id, backends)
    if holder is None:
        return None, []
    values, _ = resolve(state, node_id, backends)
    target = values.get(control.key)
    if not target:
        return None, []
    nodes = index(state)
    other = nodes.get(target)
    own = {n["id"] for n in chain(state, node_id)[0]}
    if (
        other is None
        or not is_group(other)
        or other.get("backend") != holder.get("backend")
        or other.get("group") != holder.get("group")
    ):
        return None, [
            f"{control.label}: no group {target!r} like {holder['id']!r} to compare with"
        ]
    if target in own:
        return None, [f"{control.label}: {target!r} is in this tile's own chain"]
    virtual, copy_id = _virtual(state, node_id, target)
    found, notes = resolve(virtual, copy_id, backends)
    shared = None
    group = prepared_group(virtual, copy_id, backends)
    if prepared and group is not None:
        ok, shared = prepare(virtual, group["id"], backends, memo=memo)
        shared = shared if ok else None
    return {"node": target, "values": found, "shared": shared}, notes


def reference_key(
    state: State, node_id: str, backends: Mapping[str, Backend]
) -> tuple | None:
    """Return what a tile's reference depends on: its node, its values and its shared step's key; None without a reference."""
    found, _ = reference(state, node_id, backends, prepared=False)
    if found is None:
        return None
    virtual, copy_id = _virtual(state, node_id, found["node"])
    return (
        found["node"],
        digest(found["values"]),
        shared_key(virtual, copy_id, backends),
    )


def run_node(
    state: State,
    node_id: str,
    backends: Mapping[str, Backend],
    *,
    export: bool = False,
    width_px: int | None = None,
    memo: Memo | None = None,
    theme: str | None = None,
    deployment: Mapping[str, object] | None = None,
) -> list[Element]:
    """Return a node's elements: resolve, then its view's ``export`` (if ``export`` and the view has one) or ``run``.

    The view's context: ``node`` (the id), ``span`` (the span in force: ``span``),
    ``width_px``, ``theme`` (the colour scheme and palette tokens, ``core.theme.theme``),
    ``shared`` (the result of the nearest group with a ``prepare``, only when there
    is one: ``prepare``) and ``reference`` (``reference``: the group compared with, or
    None).

    Never raises: an unknown node, backend or view, a view that raises, or a shared step
    that fails gives a ``note`` element (the traceback goes to the log, and into the
    note's ``detail``, drawn only on request); notes from resolving are added as a last
    ``note``.

    Parameters
    ----------
    state
        The cockpit state.
    node_id
        The id of the node.
    backends
        The backends, by id.
    export
        If True, the view's ``export`` runs instead of its ``run``, when the view has
        one.
    width_px
        The tile's last measured width in pixels (the shell's, in steps); None: not
        measured (before the first measure, downloads, reports).
    memo
        Where shared steps are kept (``prepare``); None: each run computes its own.
    theme
        The colour scheme, ``"light"`` or ``"dark"``; None: light.
    deployment
        What the app knows of the request: ``user``, ``locale``, ``request_id``
        (``DEPLOYMENT``; other keys and None values left out), added to the context.
        None: none (headless, reports).
    """
    node = index(state).get(node_id)
    if node is None:
        return [note(f"No node {node_id!r}.")]
    backend = backends.get(node.get("backend"))
    if backend is None:
        return [note(f"Not available: backend {node.get('backend')!r}.")]
    if is_group(node):
        return [note("A group shows no elements.")]
    view = backend.views.get(node.get("view"))
    if view is None:
        return [note(f"Not available: view {node.get('view')!r} of {backend.title}.")]
    values, notes = resolve(state, node_id, backends)
    context: dict[str, object] = {
        "node": node_id,
        "span": span(node, backends),
        "width_px": width_px,
        "theme": theme_of(theme),
    }
    context.update(
        {
            k: v
            for k, v in (deployment or {}).items()
            if k in DEPLOYMENT and v is not None
        }
    )
    group = prepared_group(state, node_id, backends)
    if group is not None:
        ok, context["shared"] = prepare(state, group["id"], backends, memo=memo)
        if not ok:
            label = backend.groups[group["group"]].label
            failed = context.pop("shared")
            return [
                note(
                    f"{group.get('title') or label}: the shared step failed (see the log).",
                    detail=failed if isinstance(failed, str) else None,
                )
            ]
    context["reference"], ref_notes = reference(state, node_id, backends, memo=memo)
    notes = notes + ref_notes
    func = view.export if export and view.export else view.run
    try:
        elements = func(values, context)
    except Exception:
        logger.exception(
            "view failed: node=%s backend=%s view=%s time=%s",
            node_id,
            backend.id,
            node.get("view"),
            time.strftime("%Y-%m-%dT%H:%M:%S"),
        )
        return [
            note(
                f"{view.label}: could not be computed (see the log).",
                detail=traceback.format_exc(),
            )
        ]
    if not isinstance(elements, list):
        logger.error(
            "view returned %s, not a list: node=%s view=%s",
            type(elements).__name__,
            node_id,
            node.get("view"),
        )
        return [note(f"{view.label}: returned no elements.")]
    return elements + ([note("; ".join(notes))] if notes else [])


def new_id(state: State, backend: str) -> str:
    """Return a free id ``<backend>-<n>``, ``n`` the next integer after the largest in use."""
    used = set(index(state))
    numbers = [0]
    for node_id in used:
        head, _, tail = node_id.rpartition("-")
        if tail.isdigit() and backend.startswith(head):
            numbers.append(int(tail))
    n = max(numbers) + 1
    while True:
        suffix = f"-{n}"
        candidate = backend[: 32 - len(suffix)] + suffix
        if candidate not in used and ID.match(candidate):
            return candidate
        n += 1


def set_values(state: State, node_id: str, changes: Mapping[str, object]) -> State:
    """Return a copy of the state with keys set at one node (a value None removes the key)."""
    new = copy.deepcopy(state)
    for node in new["nodes"]:
        if node["id"] == node_id:
            values = dict(node.get("values") or {})
            for key, value in changes.items():
                if value is None:
                    values.pop(key, None)
                else:
                    values[key] = value
            node["values"] = values
    return new


def write(
    state: State,
    node_id: str,
    changes: Mapping[str, object],
    backends: Mapping[str, Backend],
) -> tuple[State, list[str]]:
    """Return the state with value changes written from a node up its chain, and notes.

    Each key goes into the nearest node of the chain that declares it (its own view's or
    group's control) or holds it ("Own"), coerced against that control; a key no node
    declares is dropped with a note. A value equal to the one held changes nothing.
    """
    nodes, _ = _chain_of_backend(state, node_id)
    notes = []
    for key, value in changes.items():
        target = None
        for node in reversed(nodes):
            controls = {
                c.key: c for c in own_controls(node, backends) if c.kind != "action"
            }
            if key in controls:
                target = (node["id"], controls[key])
                break
            if key in (node.get("values") or {}):
                held = {c.key: c for c in _inherited(state, node["id"], backends)}
                if key in held:
                    target = (node["id"], held[key])
                    break
        if target is None:
            notes.append(
                f"{node_id}: {key!r} is declared by no node of its chain, dropped"
            )
            continue
        coerced, note_ = coerce_one(target[1], value)
        notes += [note_] if note_ else []
        if index(state)[target[0]].get("values", {}).get(key) != coerced:
            state = set_values(state, target[0], {key: coerced})
    return state, notes


def hook(node: Mapping, backends: Mapping[str, Backend]) -> object:
    """Return a node's ``on_event`` (its view's or group's), or None."""
    backend = backends.get(node.get("backend"))
    if backend is None:
        return None
    owner = (
        backend.groups.get(node.get("group"))
        if is_group(node)
        else backend.views.get(node.get("view"))
    )
    return getattr(owner, "on_event", None)


def handle_event(
    state: State, node_id: str, event: Event, backends: Mapping[str, Backend]
) -> tuple[State, list[str]]:
    """Return the state after a node's ``on_event`` (its view's or group's) answered an event, and notes.

    The hook gets the node's values in force; the keys it returns are written by
    ``write``. No hook: nothing changes. A hook that raises or returns something other
    than a mapping changes nothing (the traceback goes to the log).
    """
    node = index(state).get(node_id)
    func = hook(node, backends) if node else None
    if func is None:
        return state, []
    values, _ = resolve(state, node_id, backends)
    try:
        changes = func(values, event, {"node": node_id})
    except Exception:
        logger.exception(
            "on_event failed: node=%s event=%s", node_id, event.get("type")
        )
        return state, [f"{node_id}: the event could not be handled (see the log)"]
    if not changes:
        return state, []
    if not isinstance(changes, Mapping):
        logger.error(
            "on_event returned %s, not a mapping: node=%s",
            type(changes).__name__,
            node_id,
        )
        return state, [f"{node_id}: the event returned no changes"]
    return write(state, node_id, changes, backends)


def start_state(backends: Mapping[str, Backend]) -> State:
    """Return the default state: per backend a node of its first group with one tile per view (no group: tiles alone)."""
    state: State = {"v": 1, "nodes": []}
    for backend in backends.values():
        parent = None
        if backend.groups:
            parent = new_id(state, backend.id)
            group = next(iter(backend.groups))
            state["nodes"].append(
                {
                    "id": parent,
                    "backend": backend.id,
                    "group": group,
                    "values": {},
                    "title": backend.title,
                }
            )
        for view in backend.views:
            tile: Node = {
                "id": new_id(state, backend.id),
                "backend": backend.id,
                "view": view,
                "values": {},
            }
            if parent:
                tile["parent"] = parent
            state["nodes"].append(tile)
    return state


def children(state: State, node_id: str | None) -> list[Node]:
    """Return the nodes whose parent is ``node_id`` (None: the nodes without a parent), in order."""
    return [n for n in state.get("nodes", []) if (n.get("parent") or None) == node_id]


def pages(state: State) -> list[Node]:
    """Return the pages: the group nodes without a parent, in order."""
    return [n for n in children(state, None) if is_group(n)]


def page_of(state: State, pathname: str | None) -> str | None:
    """Return the page a path shows: ``/<page id>``, else the first page (None: the state has no group)."""
    found = [p["id"] for p in pages(state)]
    wanted = (pathname or "").strip("/")
    if wanted in found:
        return wanted
    return found[0] if found else None


def loose(state: State) -> list[dict]:
    """Return the tiles that sit in no group (no parent, or a parent that is not a group node): they show on the first page."""
    nodes = index(state)
    return [
        n
        for n in state["nodes"]
        if not is_group(n)
        and not is_group(nodes.get(n.get("parent") or "", {"view": ""}))
    ]


def on_page(state: State, page: str | None) -> list[str]:
    """Return the ids of the nodes a page draws, in reading order: the page group, its descendants, and on the first page the loose tiles."""
    found, todo = [], [page] if page else []
    while todo:
        node_id = todo.pop(0)
        if node_id in found:
            continue  # a node met twice (a cycle, or two nodes of one id) is drawn once
        found.append(node_id)
        todo += [n["id"] for n in children(state, node_id)]
    first = page_of(state, None)
    if page == first:
        found += [n["id"] for n in loose(state)]
    order = {n["id"]: i for i, n in enumerate(state["nodes"])}
    return sorted(set(found), key=order.get)
