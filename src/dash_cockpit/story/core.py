"""Story steps and how they are shown: standard library and ``dash_cockpit.core`` only.

A story is a list of ``Step``s. A step shows either a Plotly figure or a cockpit tile
(``Tile``: a backend's view with values, drawn by the view's ``run``). The same steps
are shown in every mode (``MODES``), in an HTML file (``story.html``) and in a Dash
page (``story.page``).
"""

import json
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from dash_cockpit.core.backend import Backend, as_backend
from dash_cockpit.core.elements import Element, note
from dash_cockpit.core.shared import Memo
from dash_cockpit.core.state import State, own_controls, run_node

#: How a story is shown: ``swap`` (a sticky panel per step, the active one faded in),
#: ``morph`` (one sticky chart, blended between the steps' figures by scroll position),
#: ``snap`` (as ``swap``, the page stops at each step) and ``stepper`` (one step at a
#: time, with Back and Next buttons and the arrow keys).
MODES = ("swap", "morph", "snap", "stepper")
#: The JS and CSS shared by the HTML file and the Dash page.
STATIC = Path(__file__).parent / "static"
#: The most steps a story holds.
MAX_STEPS = 200
_ANCHOR = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


@dataclass(frozen=True)
class Tile:
    """A cockpit tile as a step's content: a backend's view with values.

    Parameters
    ----------
    backend
        The backend's id.
    view
        The view's key in the backend.
    values
        Control values, of the view and of its group; keys not set take the defaults.
    group
        The group the tile sits in, by key; None: the backend's first group, if any.
    """

    backend: str
    view: str
    values: Mapping[str, object] = field(default_factory=dict)
    group: str | None = None


@dataclass(frozen=True)
class Step:
    """One step of a story: a heading, a text, and a figure or a tile.

    Parameters
    ----------
    heading
        The step's heading.
    text
        The step's text; a blank line starts a new paragraph.
    figure
        A Plotly figure: a dict, or an object with ``to_plotly_json`` (a
        ``plotly.graph_objects.Figure``).
    tile
        A cockpit tile, drawn by its view's ``run``. Give a figure or a tile, not both.
    label
        A short label for the stepper; empty: the heading.
    anchor
        The step's anchor in the address (``#<anchor>``); empty: ``step-<n>``.
    """

    heading: str
    text: str = ""
    figure: object = None
    tile: Tile | None = None
    label: str = ""
    anchor: str = ""


def check(steps: Iterable[Step], mode: str = "swap", name: str = "") -> list[Step]:
    """Return the steps as a list; raise ``ValueError`` on a story that cannot be shown.

    Parameters
    ----------
    steps
        The steps, in reading order.
    mode
        One of ``MODES``.
    name
        The story's name on its page; it prefixes the default anchors.
    """
    if not isinstance(name, str) or (name and not _ANCHOR.match(name)):
        raise ValueError(f"a story's name is a short word, not {name!r}")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, not {mode!r}")
    found = list(steps)
    if not found:
        raise ValueError("a story needs at least one step")
    if len(found) > MAX_STEPS:
        raise ValueError(f"a story holds at most {MAX_STEPS} steps")
    anchors = set()
    for i, step in enumerate(found):
        if not isinstance(step, Step):
            raise ValueError(f"step {i + 1} is not a Step")
        for key in ("heading", "text", "label", "anchor"):
            if not isinstance(getattr(step, key), str):
                found_type = type(getattr(step, key)).__name__
                raise ValueError(f"step {i + 1}: {key} must be text, not {found_type}")
        if (step.figure is None) == (step.tile is None):
            raise ValueError(f"step {i + 1} needs a figure or a tile, not both")
        if step.tile is not None and not isinstance(step.tile, Tile):
            raise ValueError(f"step {i + 1}: tile must be a Tile")
        if step.figure is not None:
            try:
                figure_dict(step.figure)
            except ValueError as error:
                raise ValueError(f"step {i + 1}: {error}") from None
        tag = anchor(step, i, name)
        if not _ANCHOR.match(tag) or tag in anchors:
            raise ValueError(f"step {i + 1}: anchor {tag!r} is invalid or repeated")
        anchors.add(tag)
    return found


def anchor(step: Step, index: int, name: str = "") -> str:
    """Return a step's anchor: its own, else ``step-<n>`` (n from 1), after ``<name>-`` if the story has a name."""
    default = f"{name}-step-{index + 1}" if name else f"step-{index + 1}"
    return step.anchor or default


def paragraphs(text: str) -> list[str]:
    """Return a step's text split at blank lines."""
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def as_backends(backends: object) -> dict[str, Backend]:
    """Return backends by id from a backend, a list of them, or a mapping of id to backend."""
    if backends is None:
        return {}
    items: list[Any]
    if isinstance(backends, Mapping) and "id" not in backends:
        items = list(backends.values())
    elif isinstance(backends, (list, tuple)):
        items = list(backends)
    else:
        items = [backends]
    found = {}
    for item in items:
        backend = item if isinstance(item, Backend) else as_backend(item)
        found[backend.id] = backend
    return found


def state_of(tile: Tile, backends: Mapping[str, Backend]) -> State:
    """Return a cockpit state that holds the tile: a group node (if the backend has groups) and the tile under it.

    The values are split: the group's keys go to the group node, the rest to the tile.
    """
    backend = backends.get(tile.backend)
    tile_node: dict = {
        "id": "tile",
        "backend": tile.backend,
        "view": tile.view,
        "values": dict(tile.values),
    }
    if backend is None or not backend.groups:
        return cast(State, {"v": 1, "nodes": [tile_node]})
    group = tile.group if tile.group in backend.groups else next(iter(backend.groups))
    group_node: dict = {"id": "group", "backend": tile.backend, "group": group}
    keys = {c.key for c in own_controls(group_node, backends)}
    group_node["values"] = {k: v for k, v in tile.values.items() if k in keys}
    tile_node["values"] = {k: v for k, v in tile.values.items() if k not in keys}
    tile_node["parent"] = "group"
    return cast(State, {"v": 1, "nodes": [group_node, tile_node]})


def figure_dict(figure: object) -> dict:
    """Return a figure as a JSON-plain dict: arrays as lists, dates as ISO text, NaN and infinities as None.

    Raises ``ValueError`` on a figure that is no mapping or holds a value JSON cannot
    write (a ``Decimal``, say).
    """
    to_json = getattr(figure, "to_plotly_json", None)
    raw = to_json() if callable(to_json) else figure
    if not isinstance(raw, Mapping):
        raise ValueError(f"a figure is a dict or has to_plotly_json, not {figure!r}")
    try:
        plain = json.loads(json.dumps(raw, default=_plain))
    except (TypeError, ValueError) as error:
        raise ValueError(f"the figure is not JSON-plain: {error}") from None
    return finite(plain)


def finite(value: object) -> Any:  # noqa: ANN401 (any JSON value)
    """Return a JSON value with every NaN and infinity replaced by None (JSON has neither)."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: finite(v) for k, v in value.items()}
    if isinstance(value, list):
        return [finite(v) for v in value]
    return value


def _plain(value: object) -> object:
    for name in ("tolist", "isoformat"):  # numpy arrays and numbers; dates
        method = getattr(value, name, None)
        if callable(method):
            return method()
    raise TypeError(f"not JSON-plain: {type(value).__name__}")


def elements(
    step: Step,
    backends: Mapping[str, Backend],
    *,
    memo: Memo | None = None,
    theme: str | None = None,
) -> list[Element]:
    """Return a step's elements: its figure, or its tile's elements (never raises for a tile).

    Parameters
    ----------
    step
        The step.
    backends
        The backends, by id.
    memo
        Where shared steps are kept; None: each tile computes its own.
    theme
        The colour scheme, ``"light"`` or ``"dark"``; None: light.
    """
    if step.tile is None:
        return [{"kind": "figure", "data": figure_dict(step.figure)}]
    if step.tile.backend not in backends:
        return [note(f"Not available: backend {step.tile.backend!r}.")]
    state = state_of(step.tile, backends)
    found = run_node(state, "tile", backends, memo=memo, theme=theme)
    return [finite(e) for e in found]
