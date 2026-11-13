"""Elements: one result of a view, as data, shared by the screen, downloads and reports."""

import json
import math
from collections.abc import Iterable
from typing import TypedDict

from dash_cockpit.core.controls import Value

#: The kinds of element and what ``data`` holds: a Plotly figure as JSON (``figure``),
#: a ``Table`` (``table``), a string (``text``, ``note``). A project adds kinds of its
#: own (any JSON-plain ``data``) by passing their renderers to ``build(elements=...)``.
KINDS = ("figure", "table", "text", "note")


class Table(TypedDict):
    """Rows of values under named columns, JSON-plain (NaN written as None)."""

    columns: list[str]
    rows: list[list[Value]]


class _Required(TypedDict):
    kind: str
    data: object


class Element(_Required, total=False):
    """One result of a view.

    - ``kind``: one of ``KINDS``, or a kind the app registers; ``data``: its payload;
    - ``id``: stable within the view, for events (default: its index);
    - ``title``, ``caption``: text around it;
    - ``table``: the data a figure draws (downloads, reports);
    - ``export_kind``: the project renderer that draws it in house style.
    """

    id: str
    title: str
    caption: str
    table: Table
    export_kind: str


def note(text: str) -> Element:
    """Return a note element: a short message in place of a result."""
    return {"kind": "note", "data": text}


def table(columns: list[str], rows: list[list[object]]) -> Table:
    """Return a table with every non-finite number written as None."""
    clean = [[None if isinstance(v, float) and not math.isfinite(v) else v for v in row] for row in rows]
    return {"columns": [str(c) for c in columns], "rows": clean}


def check_element(element: object, *, kinds: Iterable[str] = ()) -> list[str]:
    """Return the problems of an element: an unknown kind, a payload of the wrong shape, or data that ``json.dumps`` refuses.

    Parameters
    ----------
    kinds
        The kinds registered beside ``KINDS`` (the keys of ``build(elements=...)``);
        their ``data`` is checked as JSON only, their ``table``, if any, as a table.
    """
    if not isinstance(element, dict):
        return [f"not an element: {type(element).__name__}"]
    kind = element.get("kind")
    problems = []
    if kind not in KINDS and kind not in set(kinds):
        problems.append(f"unknown element kind {kind!r}")
    data = element.get("data")
    if kind == "figure" and not isinstance(data, dict):
        problems.append("a figure's data is not a dict (use json.loads(fig.to_json()))")
    if kind == "table" or "table" in element:
        found = data if kind == "table" else element.get("table")
        problems += [f"table: {p}" for p in _check_table(found)]
    if kind in ("text", "note") and not isinstance(data, str):
        problems.append(f"a {kind}'s data is not a string")
    try:
        json.dumps(element, allow_nan=False)
    except (TypeError, ValueError) as error:
        problems.append(f"not JSON: {error}")
    return problems


def _check_table(found: object) -> list[str]:
    if not isinstance(found, dict) or not isinstance(found.get("columns"), list) or not isinstance(found.get("rows"), list):
        return ["needs 'columns' and 'rows' lists"]
    width = len(found["columns"])
    if any(not isinstance(row, list) or len(row) != width for row in found["rows"]):
        return ["a row's length differs from the columns'"]
    return []
