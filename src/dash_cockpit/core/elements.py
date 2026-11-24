"""Elements: one result of a view, as data, shared by the screen, downloads and reports."""

import json
import math
from collections.abc import Iterable
from typing import TypedDict

from dash_cockpit.core.controls import Value

#: The kinds of element and what ``data`` holds: a Plotly figure as JSON (``figure``),
#: a ``Table`` (``table``), a string (``text``, ``note``). A project adds kinds of its
#: own (any JSON-plain ``data``) by passing their renderers to ``build(elements=...)``.
ELEMENT_KINDS = ("figure", "table", "text", "note")
#: The kinds that hold other elements: ``columns`` (``data``: a list of columns, each a
#: list of elements, side by side; optional ``widths``: a positive number per column,
#: their proportions) and ``stack`` (``data``: a list of rows, each a list of elements,
#: one under the other). A project kind of the same name replaces one.
CONTAINERS = ("columns", "stack")
#: The deepest nesting of containers read (a container in a container: 2).
MAX_NESTING = 4


class Table(TypedDict):
    """Rows of values under named columns, JSON-plain (NaN written as None)."""

    columns: list[str]
    rows: list[list[Value]]


class _Required(TypedDict):
    kind: str
    data: object


class Element(_Required, total=False):
    """One result of a view.

    - ``kind``: one of ``ELEMENT_KINDS``, or a kind the app registers; ``data``: its payload;
    - ``id``: stable within the view, for events (default: its index);
    - ``title``, ``caption``: text around it;
    - ``table``: the data a figure draws (downloads, reports);
    - ``export_kind``: the project renderer that draws it in house style;
    - ``info``: plain text that explains it to a reader: an (i) popover on the screen,
      text under it in reports and stories;
    - ``detail``: a note's error traceback (``note``), drawn only on request.
    """

    id: str
    title: str
    caption: str
    table: Table
    export_kind: str
    detail: str
    info: str


def note(text: str, detail: str | None = None) -> Element:
    """Return a note element: a short message in place of a result, and the error's traceback as ``detail`` when one is given (drawn only on request: ``kit.renderers.render_elements``)."""
    found: Element = {"kind": "note", "data": text}
    if detail is not None:
        found["detail"] = detail
    return found


def without_detail(element: object) -> object:
    """Return an element without the ``detail`` of its notes, inside containers too."""
    if not isinstance(element, dict):
        return element
    found = {k: v for k, v in element.items() if k != "detail"}
    if found.get("kind") in CONTAINERS and isinstance(found.get("data"), list):
        found["data"] = [
            [without_detail(e) for e in part] if isinstance(part, list) else part
            for part in found["data"]
        ]
    return found


def table(columns: list[str], rows: list[list[object]]) -> Table:
    """Return a table with every non-finite number written as None."""
    clean = [
        [None if isinstance(v, float) and not math.isfinite(v) else v for v in row]
        for row in rows
    ]
    return {"columns": [str(c) for c in columns], "rows": clean}


def is_container(element: object, kinds: Iterable[str] = ()) -> bool:
    """Return whether an element is a container (``CONTAINERS``) holding lists of elements, and not a project kind of that name (in ``kinds``)."""
    if (
        not isinstance(element, dict)
        or element.get("kind") not in CONTAINERS
        or element["kind"] in set(kinds)
    ):
        return False
    data = element.get("data")
    return isinstance(data, list) and all(isinstance(part, list) for part in data)


def flatten(elements: list, *, kinds: Iterable[str] = (), depth: int = 0) -> list:
    """Return elements with each container replaced by what it holds, in order (column by column, row by row), for downloads and reports.

    A container's ``title`` comes first as a ``text``, its ``caption`` last as a
    ``note``. Containers nested deeper than ``MAX_NESTING`` are left out.

    Parameters
    ----------
    elements
        The elements, containers among them.
    kinds
        Project kinds; one named like a container is kept as it is.
    depth
        How deep in containers the elements sit.
    """
    found = []
    for element in elements:
        if not is_container(element, kinds):
            found.append(element)
            continue
        if depth >= MAX_NESTING:
            continue
        if element.get("title"):
            found.append({"kind": "text", "data": str(element["title"])})
        found += flatten(
            [e for part in element["data"] for e in part], kinds=kinds, depth=depth + 1
        )
        if element.get("caption"):
            found.append(note(str(element["caption"])))
    return found


def check_element(element: object, *, kinds: Iterable[str] = ()) -> list[str]:
    """Return the problems of an element: an unknown kind, a payload of the wrong shape, an ``info`` that is not text, or data that ``json.dumps`` refuses.

    A container's elements are checked too, to ``MAX_NESTING`` levels.

    Parameters
    ----------
    element
        The element to check.
    kinds
        The kinds registered beside ``ELEMENT_KINDS`` (the keys of ``build(elements=...)``);
        their ``data`` is checked as JSON only, their ``table``, if any, as a table. One
        named like a container replaces it.
    """
    kinds = frozenset(kinds)
    problems = _check(element, kinds, 0)
    if not isinstance(element, dict):
        return problems
    try:
        json.dumps(element, allow_nan=False)
    except (TypeError, ValueError) as error:
        problems.append(f"not JSON: {error}")
    return problems


def _check_container(element: dict, kinds: frozenset[str], depth: int) -> list[str]:
    data, kind = element.get("data"), element["kind"]
    if not isinstance(data, list) or not all(isinstance(part, list) for part in data):
        return [f"a {kind} element's data is not a list of lists of elements"]
    if depth >= MAX_NESTING:
        return [f"containers nested deeper than {MAX_NESTING}"]
    problems = []
    widths = element.get("widths")
    if widths is not None and (
        kind != "columns" or not isinstance(widths, list) or len(widths) != len(data)
        or not all(isinstance(w, int | float) and not isinstance(w, bool) and math.isfinite(w) and w > 0 for w in widths)
    ):  # fmt: skip
        problems.append("widths: a positive number per column")
    part = "column" if kind == "columns" else "row"
    for i, items in enumerate(data):
        for j, item in enumerate(items):
            problems += [
                f"{part} {i}, element {j}: {p}" for p in _check(item, kinds, depth + 1)
            ]
    return problems


def _check(element: object, kinds: frozenset[str], depth: int) -> list[str]:
    """Return the problems of an element's shape (JSON is checked once, at the top)."""
    if not isinstance(element, dict):
        return [f"not an element: {type(element).__name__}"]
    kind = element.get("kind")
    if kind in CONTAINERS and kind not in kinds:
        return _check_container(element, kinds, depth)
    problems = []
    if "info" in element and not isinstance(element["info"], str):
        problems.append("info is text")
    if kind not in ELEMENT_KINDS and kind not in kinds:
        problems.append(f"unknown element kind {kind!r}")
    data = element.get("data")
    if kind == "figure" and not isinstance(data, dict):
        problems.append("a figure's data is not a dict (use json.loads(fig.to_json()))")
    if kind == "table" or "table" in element:
        found = data if kind == "table" else element.get("table")
        problems += [f"table: {p}" for p in _check_table(found)]
    if kind in ("text", "note") and not isinstance(data, str):
        problems.append(f"a {kind}'s data is not a string")
    if "detail" in element and not isinstance(element["detail"], str):
        problems.append("a detail is not a string")
    return problems


def _check_table(found: object) -> list[str]:
    if (
        not isinstance(found, dict)
        or not isinstance(found.get("columns"), list)
        or not isinstance(found.get("rows"), list)
    ):
        return ["needs 'columns' and 'rows' lists"]
    width = len(found["columns"])
    if any(not isinstance(row, list) or len(row) != width for row in found["rows"]):
        return ["a row's length differs from the columns'"]
    return []
