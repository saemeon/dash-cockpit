"""Backends: views (values to elements) and groups (shared controls), read by their names.

A backend imports nothing of dash-cockpit: a ``Backend`` or a plain mapping with the
same keys, read by ``as_backend``. ``check_backend`` is the conformance check a
backend's tests call.
"""

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TypedDict

from dash_cockpit.core.controls import (
    ID,
    Control,
    Value,
    coerce_one,
    conditions,
    controls_of,
    defaults,
)
from dash_cockpit.core.elements import Element, check_element
from dash_cockpit.core.theme import theme as theme_of

Values = dict[str, Value]
Context = Mapping[str, object]
#: The widths of a tile in the grid's columns: one, two, or the whole row.
SPANS = (1, 2, "full")
#: The events of a figure a view may ask for: a click on a point, a selection, a zoom
#: or pan (``relayout``).
FIGURE_EVENTS = ("click", "select", "relayout")
#: The name of an area of a layout template (a CSS grid area); ``.`` in a template is
#: an empty cell.
AREA = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]{0,31}$")
#: The most rows and columns of a layout template.
MAX_TEMPLATE = 12
#: The named heights of a tile: as its content needs (``auto``) or about twice the usual
#: (``tall``); else a number of pixels within ``HEIGHT_PX``.
HEIGHTS = ("auto", "tall")
#: The least and most height of a tile in pixels.
HEIGHT_PX = (80, 4000)
#: The shortest and longest interval of a tile's auto-refresh, in seconds.
REFRESH_S = (1, 86_400)
#: The longest link (``View.link``, ``Backend.link``, a menu item's ``href``) and
#: description read.
MAX_LINK = 2000
MAX_DESCRIPTION = 4000


class Event(TypedDict):
    """A click, a selection, a zoom, a control change, an action or a part of an element, given to ``on_event``.

    - ``type``: ``"click"``, ``"select"``, ``"relayout"`` (from a figure, those the
      view's ``events`` names), ``"change"`` (a control), ``"action"`` (a button),
      ``"element"`` (a part of a project's element), ``"menu"`` (an item of the tile's
      menu, ``View.menu``);
    - ``source``: the element id, the control key, or the menu item's id;
    - ``data``: the Dash payload (points, the axes' new ranges, the new value, the
      number of clicks); an element's ``{"target", "action", "value"}`` (``value``
      None for a click); None for a menu item.
    """

    type: str
    source: str
    data: object


@dataclass(frozen=True)
class MenuItem:
    """An item of a tile's ``⋯`` menu.

    Parameters
    ----------
    id
        Its id (``ID``), the event's ``source``.
    label
        Its text.
    href
        A link it opens in a new tab (``http://``, ``https://`` or a path from ``/``);
        None: a click reaches ``on_event`` as an event of type ``"menu"``.
    """

    id: str
    label: str
    href: str | None = None


@dataclass(frozen=True)
class View:
    """A function from values to elements, with the tile's own controls.

    Parameters
    ----------
    label
        Its name in menus and as the tile's title.
    run
        ``run(values, context) -> list[Element]``; may raise (the tile shows a note).
        ``context``: ``node`` (the tile's id), ``span`` (its span in force) and
        ``width_px`` (its last measured width in pixels; None when not measured:
        headless, downloads, reports).
    controls
        The tile's own controls.
    on_event
        ``on_event(values, event, context) -> changes``: the keys to change, with their
        new values. None: element events are ignored.
    export
        ``export(values, context) -> list[Element]``: what a download uses instead of
        ``run``. None: ``run``.
    ownable
        The group keys a tile of this view may set itself ("Own"). None: every key it
        inherits.
    span
        The tile's width in the grid's columns, one of ``SPANS``: ``1``, ``2`` or
        ``"full"`` (the whole row); a node's ``span`` overrides it.
    events
        The events of its figures that reach ``on_event``, some of ``FIGURE_EVENTS``.
        Actions and the parts of a project's elements always do.
    area
        The area of its group's layout template it is placed in (``AREA``); a node's
        ``area`` overrides it. None: the view's key.
    height
        The tile's height: ``"auto"`` (at least the usual 280 px with its frame, its
        content's without), ``"tall"`` (at least 560 px) or a number of pixels within
        ``HEIGHT_PX`` (fixed; the body scrolls).
    chrome
        False: no frame and no title bar, the elements alone; the ``⋯`` menu sits in the
        top right corner, shown while the pointer is over the tile or it has the focus
        (always, faintly, on touch screens).
    refresh
        Seconds between automatic re-runs of each of its tiles, within ``REFRESH_S``
        (for data that changes while the page is open). None: re-run only when its
        values change, or on the menu's "Refresh".
    description
        What it shows, for the menu's "About".
    link
        A link to its source (an app that shows more), in "About": ``http://``,
        ``https://`` or a path from ``/``. None: none.
    menu
        Items of its own in each tile's ``⋯`` menu, before the standard ones
        (``MenuItem`` or mappings with its keys).
    folded
        The names of its controls' sections that start folded in the settings; the
        first section not named opens. Empty: the first section opens.
    """

    label: str
    run: Callable[[Values, Context], list[Element]]
    controls: Sequence[Control] = ()
    on_event: Callable[[Values, Event, Context], Values] | None = None
    export: Callable[[Values, Context], list[Element]] | None = None
    ownable: Sequence[str] | None = None
    span: int | str = 1
    events: Sequence[str] = ("click", "select")
    area: str | None = None
    height: int | str = "auto"
    chrome: bool = True
    refresh: int | None = None
    description: str = ""
    link: str | None = None
    menu: Sequence[MenuItem] = ()
    folded: Sequence[str] = ()


@dataclass(frozen=True)
class Group:
    """A set of controls shared by the nodes that sit in a group node of this kind.

    Parameters
    ----------
    label
        Its name on screen.
    controls
        The controls shared by its children.
    on_event
        As a view's: ``on_event(values, event, context) -> changes``.
    prepare
        ``prepare(values, context) -> result``: a shared step, pure, run once per group
        node and distinct values (the group's values in force; ``context``: ``node``,
        the group node's id) and given to every tile under it as ``context["shared"]``.
        A tile gets the result of the nearest group of its chain with a ``prepare``;
        a nested group's ``prepare`` sees its own values, not another group's result.
        One that raises gives the tiles waiting for it a note (logged once); the failure
        is not kept. None: no shared step.
    reads
        The keys ``prepare`` depends on: it gets only these (those in force), and only
        a change of one of them prepares again. None: every key in force.
    layouts
        Layout templates of its tiles by name: rows of area names, as CSS
        ``grid-template-areas`` (``.`` an empty cell; each area a rectangle), a row a
        list of names or one string of names separated by spaces. A group node uses its
        ``layout`` if named here, else the first; empty: the grid of spans.
    folded
        As a view's: the names of its controls' sections that start folded.
    """

    label: str
    controls: Sequence[Control] = ()
    on_event: Callable[[Values, Event, Context], Values] | None = None
    prepare: Callable[[Values, Context], object] | None = None
    layouts: Mapping[str, Sequence[Sequence[str]]] = field(default_factory=dict)
    reads: Sequence[str] | None = None
    folded: Sequence[str] = ()


@dataclass(frozen=True)
class Backend:
    """A provider of views and groups.

    Parameters
    ----------
    id
        Its id in the state (``ID``).
    title
        Its name on screen.
    views, groups
        By key.
    version
        Recorded with saved values; raise it when a saved value's meaning changes.
    description, link
        As a view's, for "About": what the backend is, a link to its source.
    """

    id: str
    title: str
    views: Mapping[str, View]
    groups: Mapping[str, Group] = field(default_factory=dict)
    version: int = 1
    description: str = ""
    link: str | None = None


@dataclass(frozen=True)
class Lazy:
    """A backend made on first use: ``load()`` returns it (a ``Backend`` or a mapping).

    The id is given here, since the state and links name a backend by its id before it
    is made.

    Parameters
    ----------
    id
        The id of the backend ``load`` returns (``ID``).
    load
        A function without arguments; may be slow, may raise.
    title
        Its name on screen until it is loaded. Empty: the id.
    """

    id: str
    load: Callable[[], "Backend | Mapping"]
    title: str = ""


def as_lazy(obj: object) -> Lazy | None:
    """Return a ``Lazy`` from a ``Lazy`` or a mapping with its keys (``id``, ``load``, ``title``); None for anything without ``load`` (a backend).

    Raises ``ValueError`` on an invalid id or a ``load`` that is not callable.
    """
    load = _get(obj, "load")
    if load is None:
        return None
    lazy_id = _get(obj, "id")
    if not isinstance(lazy_id, str) or not ID.match(lazy_id):
        raise ValueError(f"backend id {lazy_id!r} does not match {ID.pattern}")
    if not callable(load):
        raise ValueError(f"backend {lazy_id!r}: 'load' is not callable")
    return Lazy(id=lazy_id, load=load, title=str(_get(obj, "title", "") or ""))


def _get(obj: object, name: str, fallback: object = None) -> object:
    if isinstance(obj, Mapping):
        return obj.get(name, fallback)
    return getattr(obj, name, fallback)


def _view(key: str, obj: object) -> View:
    run = _get(obj, "run")
    if not callable(run):
        raise ValueError(f"view {key!r}: 'run' is not callable")
    return View(
        label=str(_get(obj, "label", key)),
        run=run,
        controls=tuple(controls_of(_get(obj, "controls", ()) or ())),
        on_event=_get(obj, "on_event"),
        export=_get(obj, "export"),
        ownable=_ownable(key, _get(obj, "ownable")),
        span=_span(key, _get(obj, "span", 1)),
        events=_events(key, _get(obj, "events", ("click", "select"))),
        area=_area(key, _get(obj, "area")),
        height=_height(key, _get(obj, "height", "auto")),
        chrome=_flag(key, "chrome", _get(obj, "chrome", True)),
        refresh=_refresh(key, _get(obj, "refresh")),
        description=_description(f"view {key!r}", _get(obj, "description")),
        link=link_of(f"view {key!r}", "link", _get(obj, "link")),
        menu=_menu(key, _get(obj, "menu")),
        folded=_folded(f"view {key!r}", _get(obj, "folded")),
    )


def _menu(key: str, raw: object) -> tuple[MenuItem, ...]:
    if raw is None:
        return ()
    if isinstance(raw, str) or not isinstance(raw, Sequence):
        raise ValueError(f"view {key!r}: 'menu' is a list of items (id, label, href)")
    found = []
    for item in raw:
        item_id, label = _get(item, "id"), _get(item, "label")
        if (
            not isinstance(item_id, str)
            or not ID.match(item_id)
            or not isinstance(label, str)
            or not label
        ):
            raise ValueError(
                f"view {key!r}: a menu item needs an id matching {ID.pattern} and a label"
            )
        found.append(
            MenuItem(
                id=item_id,
                label=label,
                href=link_of(
                    f"view {key!r}, menu item {item_id!r}", "href", _get(item, "href")
                ),
            )
        )
    ids = [i.id for i in found]
    if len(set(ids)) < len(ids):
        raise ValueError(f"view {key!r}: menu item ids used twice")
    return tuple(found)


def _description(where: str, raw: object) -> str:
    if raw is None:
        return ""
    if not isinstance(raw, str) or len(raw) > MAX_DESCRIPTION:
        raise ValueError(
            f"{where}: 'description' is text of at most {MAX_DESCRIPTION} characters"
        )
    return raw


def link_of(where: str, name: str, raw: object) -> str | None:
    """Return a link as given: None, or ``http://``, ``https://`` or a path from ``/`` (not ``//``) of at most ``MAX_LINK`` characters.

    Raises ``ValueError`` on anything else (a ``javascript:`` link among them).
    """
    if raw is None:
        return None
    safe = (
        isinstance(raw, str)
        and len(raw) <= MAX_LINK
        and (
            raw.startswith(("http://", "https://"))
            or (raw.startswith("/") and not raw.startswith("//"))
        )
    )
    if not safe:
        raise ValueError(
            f"{where}: {name!r} is a link from http://, https:// or /, at most {MAX_LINK} characters"
        )
    return raw


def _refresh(key: str, raw: object) -> int | None:
    if raw is None or (
        isinstance(raw, int)
        and not isinstance(raw, bool)
        and REFRESH_S[0] <= raw <= REFRESH_S[1]
    ):
        return raw
    raise ValueError(f"view {key!r}: 'refresh' is None or seconds in {list(REFRESH_S)}")


def _height(key: str, raw: object) -> int | str:
    if raw in HEIGHTS or (
        isinstance(raw, int)
        and not isinstance(raw, bool)
        and HEIGHT_PX[0] <= raw <= HEIGHT_PX[1]
    ):
        return raw
    raise ValueError(
        f"view {key!r}: 'height' is one of {list(HEIGHTS)} or pixels in {list(HEIGHT_PX)}"
    )


def _flag(key: str, name: str, raw: object) -> bool:
    if not isinstance(raw, bool):
        raise ValueError(f"view {key!r}: {name!r} is True or False")
    return raw


def _area(key: str, raw: object) -> str | None:
    if raw is not None and (not isinstance(raw, str) or not AREA.match(raw)):
        raise ValueError(f"view {key!r}: 'area' does not match {AREA.pattern}")
    return raw


def layouts_of(key: str, raw: object) -> dict[str, tuple[tuple[str, ...], ...]]:
    """Return a group's layout templates, each as a tuple of rows of area names.

    Raises ``ValueError`` on a template that is not a rectangle of names, or one whose
    area is not a rectangle.
    """
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ValueError(f"group {key!r}: 'layouts' is a mapping of name -> rows")
    found = {}
    for name, rows in raw.items():
        where = f"group {key!r}, layout {name!r}"
        if not isinstance(name, str) or not AREA.match(name):
            raise ValueError(f"{where}: a name matching {AREA.pattern}")
        found[name] = template_of(where, rows)
    return found


def template_of(where: str, rows: object) -> tuple[tuple[str, ...], ...]:
    """Return a layout template as a tuple of rows of area names (a row a list of names or one string of them).

    Raises ``ValueError`` (its message begins with ``where``) on rows that are not a
    rectangle of names, or an area that is not a rectangle.
    """
    if isinstance(rows, str) or not isinstance(rows, Sequence) or not rows:
        raise ValueError(f"{where}: rows of area names")
    grid = tuple(
        tuple(row.split()) if isinstance(row, str) else tuple(row) for row in rows
    )
    if (
        len(grid) > MAX_TEMPLATE
        or not grid[0]
        or len(grid[0]) > MAX_TEMPLATE
        or any(len(row) != len(grid[0]) for row in grid)
    ):
        raise ValueError(
            f"{where}: rows of the same length, at most {MAX_TEMPLATE} by {MAX_TEMPLATE}"
        )
    if not all(
        isinstance(c, str) and (c == "." or AREA.match(c)) for row in grid for c in row
    ):
        raise ValueError(
            f"{where}: cells are area names matching {AREA.pattern} or '.'"
        )
    for area in {c for row in grid for c in row} - {"."}:
        cells = {
            (r, c)
            for r, row in enumerate(grid)
            for c, cell in enumerate(row)
            if cell == area
        }
        rows_, cols = {r for r, _ in cells}, {c for _, c in cells}
        if len(cells) != (max(rows_) - min(rows_) + 1) * (max(cols) - min(cols) + 1):
            raise ValueError(f"{where}: area {area!r} is not a rectangle")
    return grid


def _events(key: str, raw: object) -> tuple[str, ...]:
    if (
        isinstance(raw, str)
        or not isinstance(raw, Sequence | set | frozenset)
        or not set(raw) <= set(FIGURE_EVENTS)
    ):
        raise ValueError(f"view {key!r}: 'events' is a list of {list(FIGURE_EVENTS)}")
    return tuple(raw)


def is_span(value: object) -> bool:
    """Return whether a value is one of ``SPANS`` (``True`` is not ``1``)."""
    return not isinstance(value, bool) and value in SPANS


def _span(key: str, raw: object) -> int | str:
    if not is_span(raw):
        raise ValueError(f"view {key!r}: 'span' is one of {list(SPANS)}")
    return raw


def _ownable(key: str, raw: object) -> tuple[str, ...] | None:
    if raw is None:
        return None
    if (
        isinstance(raw, str)
        or not isinstance(raw, Sequence | set | frozenset)
        or not all(isinstance(k, str) for k in raw)
    ):
        raise ValueError(f"view {key!r}: 'ownable' is a list of keys")
    return tuple(raw)


def _group(key: str, obj: object) -> Group:
    prepare = _get(obj, "prepare")
    if prepare is not None and not callable(prepare):
        raise ValueError(f"group {key!r}: 'prepare' is not callable")
    return Group(
        label=str(_get(obj, "label", key)),
        controls=tuple(controls_of(_get(obj, "controls", ()) or ())),
        on_event=_get(obj, "on_event"),
        prepare=prepare,
        layouts=layouts_of(key, _get(obj, "layouts")),
        reads=_reads(key, _get(obj, "reads")),
        folded=_folded(f"group {key!r}", _get(obj, "folded")),
    )


def _folded(owner: str, raw: object) -> tuple[str, ...]:
    if raw is None:
        return ()
    if (
        isinstance(raw, str)
        or not isinstance(raw, Sequence | set | frozenset)
        or not all(isinstance(k, str) for k in raw)
    ):
        raise ValueError(f"{owner}: 'folded' is a list of section names")
    return tuple(raw)


def _reads(key: str, raw: object) -> tuple[str, ...] | None:
    if raw is None:
        return None
    if (
        isinstance(raw, str)
        or not isinstance(raw, Sequence | set | frozenset)
        or not all(isinstance(k, str) for k in raw)
    ):
        raise ValueError(f"group {key!r}: 'reads' is a list of keys")
    return tuple(raw)


def read_values(group: Group, values: Values) -> Values:
    """Return the values a group's ``prepare`` gets: those its ``reads`` names (all without ``reads``)."""
    if group.reads is None:
        return dict(values)
    return {k: values[k] for k in group.reads if k in values}


def as_backend(obj: "Backend | Mapping") -> Backend:
    """Return a backend from a ``Backend`` or a mapping with the same keys (views, groups and controls as mappings too).

    Raises ``ValueError`` on a backend that cannot be read (an invalid id, a view
    without ``run``, an unknown control field or kind).
    """
    backend_id = _get(obj, "id")
    if not isinstance(backend_id, str) or not ID.match(backend_id):
        raise ValueError(f"backend id {backend_id!r} does not match {ID.pattern}")
    views = _get(obj, "views", {})
    groups = _get(obj, "groups", {})
    groups = {} if groups is None else groups
    if not isinstance(views, Mapping) or not isinstance(groups, Mapping):
        raise ValueError(f"backend {backend_id!r}: views and groups are mappings")
    version = _get(obj, "version", 1)
    if isinstance(version, bool) or not isinstance(version, int):
        raise ValueError(f"backend {backend_id!r}: version is an integer")
    return Backend(
        id=backend_id,
        title=str(_get(obj, "title", backend_id)),
        views={str(k): _view(str(k), v) for k, v in views.items()},
        groups={str(k): _group(str(k), g) for k, g in groups.items()},
        version=version,
        description=_description(f"backend {backend_id!r}", _get(obj, "description")),
        link=link_of(f"backend {backend_id!r}", "link", _get(obj, "link")),
    )


def group_defaults(backend: Backend) -> Values:
    """Return the defaults of every group's controls (the first group declaring a key wins): what a view sees for a key no group in its chain declares."""
    return defaults(list(group_controls(backend).values()))


def group_controls(backend: Backend) -> dict[str, Control]:
    """Return every group's controls by key, actions left out (the first group declaring a key wins)."""
    found: dict[str, Control] = {}
    for group in backend.groups.values():
        for control in group.controls:
            if control.kind != "action":
                found.setdefault(control.key, control)
    return found


def check_backend(backend: Backend, *, kinds: Iterable[str] = ()) -> list[str]:
    """Return the problems of a backend; empty when it conforms.

    - every control's default coerces without a note;
    - every ``when`` names a declared key (a view's: its own or a group's);
    - no group and view share a key with a different kind;
    - every key a view's ``ownable`` names is a group's;
    - every key a group's ``reads`` names is a group's;
    - every section a group's or a view's ``folded`` names is one of its controls';
    - a ``ref`` control is declared by a group, at most one per backend;
    - every group's ``prepare`` with default values does not raise;
    - every view's ``run`` with default values (and, when a group has a ``prepare``,
      the first such group's result as ``context["shared"]``) returns a list of
      elements of known kinds whose payloads pass ``json.dumps``.

    Parameters
    ----------
    backend
        The backend to check.
    kinds
        The element kinds the app registers beside ``core.elements.ELEMENT_KINDS`` (the keys of
        ``build(elements=...)``).
    """
    kinds = frozenset(kinds)
    problems = []
    group_keys = {c.key: c.kind for g in backend.groups.values() for c in g.controls}
    for owner, controls, scope in _owners(backend, group_keys):
        for control in controls:
            _, note = coerce_one(control, control.default)
            if note:
                problems.append(f"{owner}: default of {control.key!r}: {note}")
            for other, _ in conditions(control.when):
                names = other if isinstance(other, frozenset) else {other}
                if missing := sorted(set(names) - scope):
                    problems.append(
                        f"{owner}: 'when' of {control.key!r} names undeclared {missing}"
                    )
            kind = group_keys.get(control.key)
            if kind is not None and kind != control.kind:
                problems.append(
                    f"{owner}: {control.key!r} is a {control.kind} here and a {kind} in a group"
                )
    for key, view in backend.views.items():
        if view.ownable is not None and (
            unknown := sorted(set(view.ownable) - set(group_keys))
        ):
            problems.append(
                f"view {key!r}: 'ownable' names keys no group declares: {unknown}"
            )
    refs = [
        (f"group {k!r}", c.key)
        for k, g in backend.groups.items()
        for c in g.controls
        if c.kind == "ref"
    ]
    refs += [
        (f"view {k!r}", c.key)
        for k, v in backend.views.items()
        for c in v.controls
        if c.kind == "ref"
    ]
    problems += [
        f"{owner}: the ref control {key!r} belongs to a group"
        for owner, key in refs
        if owner.startswith("view")
    ]
    if len(refs) > 1:
        problems.append(
            f"at most one ref control per backend, not {len(refs)}: {[k for _, k in refs]}"
        )
    for key, group in backend.groups.items():
        if group.reads is not None and (
            unknown := sorted(set(group.reads) - set(group_keys))
        ):
            problems.append(
                f"group {key!r}: 'reads' names keys no group declares: {unknown}"
            )
    owners: list[tuple[str, Group | View]] = [
        (f"group {k!r}", g) for k, g in backend.groups.items()
    ]
    owners += [(f"view {k!r}", v) for k, v in backend.views.items()]
    for owner, part in owners:
        names = {c.section for c in part.controls if c.section}
        problems += [
            f"{owner}: 'folded' names no section {name!r}"
            for name in part.folded
            if name not in names
        ]
    shared = group_defaults(backend)
    context: dict[str, object] = {
        "node": "check",
        "theme": theme_of(),
        "reference": None,
    }
    for key, group in backend.groups.items():
        if group.prepare is None:
            continue
        try:
            result = group.prepare(
                read_values(group, {**shared, **defaults(group.controls)}),
                {"node": "check"},
            )
        except Exception as error:
            problems.append(
                f"group {key!r}: prepare raised {type(error).__name__}: {error}"
            )
            continue
        # the views run with the result of the first group with a prepare
        context.setdefault("shared", result)
    for key, view in backend.views.items():
        values = {**shared, **defaults(view.controls)}
        try:
            elements = view.run(values, dict(context))
        except Exception as error:
            problems.append(f"view {key!r}: run raised {type(error).__name__}: {error}")
            continue
        if not isinstance(elements, list):
            problems.append(
                f"view {key!r}: run returned {type(elements).__name__}, not a list"
            )
            continue
        problems += [
            f"view {key!r}, element {i}: {p}"
            for i, e in enumerate(elements)
            for p in check_element(e, kinds=kinds)
        ]
    return problems


def _owners(
    backend: Backend, group_keys: Mapping[str, str]
) -> list[tuple[str, Sequence[Control], set[str]]]:
    owners = [
        (f"group {k!r}", g.controls, {c.key for c in g.controls})
        for k, g in backend.groups.items()
    ]
    owners += [
        (f"view {k!r}", v.controls, {c.key for c in v.controls} | set(group_keys))
        for k, v in backend.views.items()
    ]
    return owners
