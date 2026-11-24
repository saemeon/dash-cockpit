"""Controls as data: what can be set, its coercion and its visibility.

A ``Control`` describes one settable value. ``coerce`` turns whatever a component, a
link or a preset holds into JSON-plain values and never raises; ``visible`` says which
controls are shown, from their ``when``.
"""

import json
import math
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, fields

Value = str | int | float | bool | None | list | dict
Condition = tuple[str | frozenset[str], tuple]

#: The ids of backends and nodes.
ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
#: The kinds of control. ``action`` is a button: it holds no value; ``json`` holds a
#: JSON object or list; ``ref`` names another group node (a reference) or none (``""``).
CONTROL_KINDS = frozenset(
    {
        "select",
        "multiselect",
        "radio",
        "checklist",
        "switch",
        "slider",
        "range",
        "number",
        "action",
        "json",
        "ref",
    }
)
#: Kinds that choose among ``options``.
CHOICE_KINDS = frozenset({"select", "multiselect", "radio", "checklist"})
#: Kinds that hold several values (a list).
LIST_KINDS = frozenset({"multiselect", "checklist", "range"})
#: The longest string a value may hold.
MAX_STRING = 1000
#: When a slider or range sends its value: on release (``mouseup``) or while it moves (``drag``).
UPDATEMODES = ("mouseup", "drag")
#: The longest JSON a ``json`` control's value may be written as (compact), in characters.
JSON_SIZE = 10_000
#: The deepest nesting of a ``json`` control's value (an object in a list: 2).
JSON_DEPTH = 6
#: The longest ``help`` of a control, in characters.
MAX_HELP = 2000


@dataclass(frozen=True)
class Control:
    """One settable value, as data.

    Parameters
    ----------
    key
        The value's name, unique among the controls a node declares.
    label
        Its text in the settings.
    kind
        One of ``CONTROL_KINDS``: ``select``, ``radio`` (one of ``options``), ``multiselect``,
        ``checklist`` (several of ``options``), ``switch`` (on or off), ``slider``,
        ``number`` (a number in ``[min, max]``), ``range`` (several numbers, sorted),
        ``action`` (a button, no value), ``json`` (a JSON object or list, at most
        ``JSON_SIZE`` characters and ``JSON_DEPTH`` levels; usually ``hidden``, else
        drawn read-only), ``ref`` (the id of another group node of the same backend and
        group, the reference, or ``""`` for none; declared by a group, its choices
        drawn from the state).
    default
        The value at first. None: the first option (none for several), else ``min``,
        else the kind's empty value (``json``: ``{}``).
    options
        The choices, ordered: ``(value, label)`` pairs, or a mapping value -> label.
    min, max, step, marks
        A number's range, step and labelled points (value -> label).
    when
        Shown only while a condition holds: ``(key, allowed values)``, the key a
        frozenset for "any of these keys"; or a tuple of conditions, all of which hold.
    section
        The section it is drawn in, by name (one collapsible section per name, in
        first-seen order); empty: before the sections.
    updatemode
        A slider's or range's: one of ``UPDATEMODES``, ``mouseup`` (its value is sent
        when released) or ``drag`` (while it moves: the tiles follow the hand).
    hidden
        Never drawn (not in the navbar or the drawer, not offered as "Own"), but held
        like any other value: in force, coerced, written by events, kept in links and
        presets.
    validate
        A ``json`` control's: ``validate(value) -> problem or None``, after the checks
        of shape and size; a problem (or an exception) gives the default and a note.
    help
        Plain text that explains the control to a reader, at most ``MAX_HELP``
        characters; the shell shows it in an (i) popover beside the label. Empty: no
        (i).
    """

    key: str
    label: str
    kind: str
    default: Value = None
    options: Sequence[tuple[Value, str]] | Mapping[Value, str] | None = None
    min: float | None = None
    max: float | None = None
    step: float | None = None
    marks: Mapping[float, str] | None = None
    when: Condition | tuple[Condition, ...] | None = None
    section: str = ""
    updatemode: str = "mouseup"
    hidden: bool = False
    validate: "Callable[[object], str | None] | None" = None
    help: str = ""


_FIELDS = frozenset(f.name for f in fields(Control))


def controls_of(spec: Iterable["Control | Mapping"]) -> list[Control]:
    """Return controls from controls or mappings with the same keys.

    Options become ``(value, label)`` pairs, ``when`` a tuple. Raises ``ValueError`` on
    an unknown field, an unknown kind or update mode, a ``hidden`` not a bool, a
    ``validate`` not a function of a ``json`` control, a ``help`` not text of at
    most ``MAX_HELP`` characters, or a key used twice: a backend's controls are code,
    checked once at set-up.
    """
    found = []
    for item in spec:
        if isinstance(item, Mapping):
            unknown = set(item) - _FIELDS
            if unknown:
                raise ValueError(
                    f"control {item.get('key')!r}: unknown fields {sorted(unknown)}"
                )
            item = Control(**item)
        if not isinstance(item, Control):
            raise ValueError(f"not a control: {item!r}")
        if item.kind not in CONTROL_KINDS:
            raise ValueError(f"control {item.key!r}: unknown kind {item.kind!r}")
        if item.updatemode not in UPDATEMODES:
            raise ValueError(
                f"control {item.key!r}: updatemode is one of {list(UPDATEMODES)}"
            )
        if not isinstance(item.hidden, bool):
            raise ValueError(f"control {item.key!r}: hidden is True or False")
        if item.validate is not None and (
            item.kind != "json" or not callable(item.validate)
        ):
            raise ValueError(
                f"control {item.key!r}: validate is a function, of a json control"
            )
        if not isinstance(item.help, str) or len(item.help) > MAX_HELP:
            raise ValueError(
                f"control {item.key!r}: help is text of at most {MAX_HELP} characters"
            )
        options = None if item.options is None else tuple(_pairs(item.options))
        found.append(
            Control(**{**_asdict(item), "options": options, "when": _when(item.when)})
        )
    keys = [c.key for c in found]
    twice = sorted({k for k in keys if keys.count(k) > 1})
    if twice:
        raise ValueError(f"control keys used twice: {twice}")
    return found


def _asdict(control: Control) -> dict:
    return {name: getattr(control, name) for name in _FIELDS}


def _pairs(options: Sequence | Mapping) -> list[tuple[Value, str]]:
    if isinstance(options, Mapping):
        return [(value, str(label)) for value, label in options.items()]
    pairs = []
    for option in options:
        if isinstance(option, list | tuple) and len(option) == 2:
            pairs.append((option[0], str(option[1])))
        else:
            pairs.append((option, str(option)))
    return pairs


def _when(when: object) -> Condition | tuple[Condition, ...] | None:
    if when is None:
        return None
    if (
        isinstance(when, list | tuple)
        and len(when) == 2
        and isinstance(when[0], str | frozenset)
    ):
        return (when[0], tuple(when[1]))
    return tuple((key, tuple(allowed)) for key, allowed in when)


def conditions(when: object) -> tuple[Condition, ...]:
    """Return a control's ``when`` as a tuple of conditions (one condition, or none, too)."""
    if when is None:
        return ()
    return (when,) if isinstance(when[0], str | frozenset) else tuple(when)


def options(control: Control) -> list[tuple[Value, str]]:
    """Return a control's options as ``(value, label)`` pairs, in order."""
    return _pairs(control.options) if control.options is not None else []


def plain(value: object) -> object:
    """Return a value as JSON holds it (a tuple as a list)."""
    return json.loads(json.dumps(value))


def default(control: Control) -> Value:
    """Return a control's value at first."""
    if control.kind == "action":
        return None
    if control.default is not None:
        return plain(control.default)
    if control.kind == "json":
        return {}
    if control.kind == "ref":
        return ""
    if control.options:
        return (
            []
            if control.kind in ("checklist", "multiselect")
            else options(control)[0][0]
        )
    if control.min is not None:
        return [control.min, control.max] if control.kind == "range" else control.min
    return {"switch": False, "checklist": [], "multiselect": [], "range": []}.get(
        control.kind
    )


def defaults(controls: Sequence[Control]) -> dict[str, Value]:
    """Return every control's value at first, by key (actions hold none)."""
    return {c.key: default(c) for c in controls if c.kind != "action"}


def _same(a: object, b: object) -> bool:
    """Return whether two scalars are the same value (``True`` is not ``1``)."""
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def _option(control: Control, value: object) -> tuple[bool, Value]:
    """Return whether a scalar is one of the options, and the option's own value."""
    for option, _ in options(control):
        if _same(option, value):
            return True, option
    return False, None


def _scalar(value: object) -> bool:
    return value is None or isinstance(value, str | int | float | bool)


def _number(control: Control, value: object) -> tuple[Value, str | None]:
    """Return a number within the control's range (an int if its step is whole), and a note."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return default(control), f"{control.label}: {_short(value)} is not a number"
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return default(control), f"{control.label}: {_short(value)} is not a number"
    if not math.isfinite(number):
        return default(control), f"{control.label}: {_short(value)} is not a number"
    note = None
    if control.min is not None and number < control.min:
        number, note = float(control.min), f"{control.label}: at least {control.min:g}"
    if control.max is not None and number > control.max:
        number, note = float(control.max), f"{control.label}: at most {control.max:g}"
    whole = control.step is not None and float(control.step).is_integer()
    return (round(number) if whole else number), note


def _short(value: object) -> str:
    text = repr(value)
    return text if len(text) <= 40 else text[:37] + "..."


def coerce_one(control: Control, value: object) -> tuple[Value, str | None]:
    """Return one control's value from what a component, a link or a preset holds, and a note if it had to change.

    Missing (None) gives the default without a note. Numbers are clamped to their range;
    a choice not among the options gives the default (``""`` stays when it is an
    option); several choices keep the known ones; a range is the numbers sorted; a
    switch is True or False; a ``json`` value is an object or a list (or text holding
    one) within ``JSON_SIZE`` and ``JSON_DEPTH``, passing its ``validate``. A value of the
    wrong type, a nested list, an unhashable item or a string over ``MAX_STRING``
    characters gives the default and a note. The result is JSON-plain (lists, not
    tuples).
    """
    if control.kind == "action":
        return None, None
    if value is None:
        return default(control), None
    if control.kind == "json":
        return _coerce_json(control, value)
    if control.kind == "ref":
        if value == "" or (isinstance(value, str) and ID.match(value)):
            return value, None
        return default(control), f"{control.label}: {_short(value)} is not a node id"
    if isinstance(value, str) and len(value) > MAX_STRING:
        return default(control), f"{control.label}: text too long"
    if control.kind in LIST_KINDS:
        return _coerce_list(control, value)
    if not _scalar(value):
        return default(
            control
        ), f"{control.label}: {_short(value)} is not a single value"
    if control.kind == "switch":
        if isinstance(value, bool):
            return value, None
        return default(control), f"{control.label}: {_short(value)} is not on or off"
    if control.kind in ("slider", "number"):
        if value == "":
            return default(control), None
        return _number(control, value)
    known, option = _option(control, value)
    if known:
        return option, None
    if value == "":
        return default(control), None
    return default(control), f"{control.label}: {_short(value)} is not an option"


def json_problem(value: object) -> str | None:
    """Return why a value is not JSON within ``JSON_SIZE`` characters and ``JSON_DEPTH`` levels, or None."""
    try:
        text = json.dumps(value, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError, RecursionError):
        return "not JSON"
    if len(text) > JSON_SIZE:
        return f"over {JSON_SIZE} characters"
    if _depth(value) > JSON_DEPTH:
        return f"nested deeper than {JSON_DEPTH}"
    return None


def _depth(value: object, level: int = 0) -> int:
    if level > JSON_DEPTH:
        return level
    if isinstance(value, dict):
        return max([_depth(v, level + 1) for v in value.values()], default=level + 1)
    if isinstance(value, list | tuple):
        return max([_depth(v, level + 1) for v in value], default=level + 1)
    return level


def _coerce_json(control: Control, value: object) -> tuple[Value, str | None]:
    if isinstance(value, str):
        if len(value) > JSON_SIZE:
            return default(control), f"{control.label}: over {JSON_SIZE} characters"
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            return default(control), f"{control.label}: not JSON"
    if not isinstance(value, dict | list | tuple):
        return default(
            control
        ), f"{control.label}: {_short(value)} is not a JSON object or list"
    if problem := json_problem(value):
        return default(control), f"{control.label}: {problem}"
    found = plain(value)
    if control.validate is not None:
        try:
            problem = control.validate(found)
        except Exception as error:
            problem = f"not valid ({type(error).__name__})"
        if problem:
            return default(control), f"{control.label}: {problem}"
    return found, None


def _coerce_list(control: Control, value: object) -> tuple[Value, str | None]:
    if isinstance(value, tuple):
        value = list(value)
    if control.kind != "range" and _scalar(value) and value != "":
        value = [value]
    if not isinstance(value, list) or not all(
        _scalar(v) and v is not None for v in value
    ):
        return default(
            control
        ), f"{control.label}: {_short(value)} is not a list of values"
    if control.kind == "range":
        numbers = [_number(control, v) for v in value]
        if len(numbers) < 2 or any(_bad_number(v) for v in value):
            return default(control), f"{control.label}: {_short(value)} is not a range"
        notes = [n for _, n in numbers if n]
        return sorted(n for n, _ in numbers), (notes[0] if notes else None)
    chosen, unknown = [], []
    for item in value:
        known, option = _option(control, item)
        if known and not any(_same(option, c) for c in chosen):
            chosen.append(option)
        elif not known:
            unknown.append(item)
    note = (
        f"{control.label}: {_short(unknown)} not among the options" if unknown else None
    )
    # a multiselect left empty takes its default: something is always chosen
    if control.kind == "multiselect" and not chosen:
        return default(control), note
    return chosen, note


def _bad_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return True
    try:
        return not math.isfinite(float(value))
    except (ValueError, OverflowError):
        return True


def coerce(
    controls: Sequence[Control], raw: Mapping[str, object]
) -> tuple[dict[str, Value], list[str]]:
    """Return every control's value (missing: the default) and the notes on values that had to change.

    Keys of ``raw`` that no control declares are dropped; actions hold no value. Never
    raises.
    """
    values, notes = {}, []
    raw = raw if isinstance(raw, Mapping) else {}
    for control in controls:
        if control.kind == "action":
            continue
        values[control.key], note = coerce_one(control, raw.get(control.key))
        notes += [note] if note else []
    return values, notes


def visible(
    controls: Sequence[Control], values: Mapping[str, Value]
) -> dict[str, bool]:
    """Return whether each control is shown, given the values (its ``when``)."""
    return {
        c.key: all(
            _met(values, other, allowed) for other, allowed in conditions(c.when)
        )
        for c in controls
    }


def _met(
    values: Mapping[str, Value], other: str | frozenset[str], allowed: tuple
) -> bool:
    if isinstance(other, frozenset):
        return any(_holds(values.get(key), allowed) for key in other)
    return _holds(values.get(other), allowed)


def _holds(value: object, allowed: tuple) -> bool:
    """Return whether a value is one of ``allowed``, or (several values) has one among them."""
    items = value if isinstance(value, list | tuple) else [value]
    return any(_same(item, a) for item in items for a in allowed if _scalar(item))


def sections(controls: Sequence[Control]) -> list[tuple[str, list[Control]]]:
    """Return the controls by ``section``, in first-seen order; the controls without one first (section ``""``), if any."""
    found: dict[str, list[Control]] = {}
    for control in controls:
        found.setdefault(control.section or "", []).append(control)
    first = [("", found.pop(""))] if "" in found else []
    return [*first, *found.items()]
