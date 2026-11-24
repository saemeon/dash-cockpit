"""A change of the state store as a ``dash.Patch`` of the nodes it touches, so two writers that read the same state do not undo each other."""

from dash import Patch, no_update

from dash_cockpit.core.state import State


def changes(before: State, after: State) -> object:
    """Return the change from ``before`` to ``after``: a ``dash.Patch`` of each changed node, a key of its ``values`` or a field at a time; ``no_update`` for no change; ``after`` itself when nodes were added, removed or reordered, or a key beside ``nodes`` changed.

    A patch is applied in the browser to the store as it is then, so a write to one
    node keeps another writer's write to another node or key. It addresses nodes by
    their place in ``nodes``: a writer that adds, removes or moves nodes sends the
    whole state.
    """
    if after is before or after == before:
        return no_update
    old, new = before.get("nodes", []), after.get("nodes", [])
    same_keys = {k for k in before if k != "nodes"} == {
        k for k in after if k != "nodes"
    }
    if (
        [n.get("id") for n in old] != [n.get("id") for n in new]
        or not same_keys
        or any(before.get(k) != after.get(k) for k in after if k != "nodes")
    ):
        return after
    found = Patch()
    for i, (was_node, now_node) in enumerate(zip(old, new, strict=True)):
        if was_node == now_node:
            continue
        # plain mappings: a node's fields are walked by name
        was: dict = dict(was_node)
        now: dict = dict(now_node)
        node = found["nodes"][i]
        for field in [*was, *(k for k in now if k not in was)]:
            if field not in now:
                del node[field]
            elif (
                field == "values"
                and isinstance(was.get("values"), dict)
                and isinstance(now["values"], dict)
            ):
                _values(node["values"], was["values"], now["values"])
            elif field not in was or was[field] != now[field]:
                node[field] = now[field]
    return found


def _values(target: Patch, was: dict, now: dict) -> None:
    for key in [*was, *(k for k in now if k not in was)]:
        if key not in now:
            del target[key]
        elif key not in was or was[key] != now[key]:
            target[key] = now[key]
