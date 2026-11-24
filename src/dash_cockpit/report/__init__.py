"""Reports: a recipe of tiles (pinned, in order), each run for export, its elements written as Word, PowerPoint, HTML or PDF.

Headless: imports no Dash, so a report can be built from a script. Needs the extra
``report`` (dash-reportbuilder; kaleido draws the figures).

- ``recipe``: the recipe of a state's tiles (default: a page's: an app page's in its
  areas' order, else a top-level group's in reading order);
- ``read``: a recipe from a file's text, a dict or a link token, with the limits of
  saved formats;
- ``elements``: the report's elements of a recipe, and notes;
- ``build_report``: the report's bytes in a format (``formats()``: those available here);
- ``plugin``: the shell's "Report" dialog, ``build(report=report.plugin())`` (``ui``,
  which imports Dash on first use).
"""

import datetime
import importlib.util
import json
import logging
import math
import shutil
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any, cast

from dash_reportbuilder import (
    CaptionElement,
    DocxBackend,
    FigureElement,
    HeadingElement,
    HtmlBackend,
    ParagraphElement,
    PptxBackend,
    Report,
    TableElement,
    TypstBackend,
    figures,
)

from dash_cockpit.core.backend import Backend, as_backend, as_lazy
from dash_cockpit.core.elements import Element, Table, flatten
from dash_cockpit.core.pages import as_pages, placed
from dash_cockpit.core.saved import MAX_JSON, decode_token, read_recipe, write_recipe
from dash_cockpit.core.shared import Memo
from dash_cockpit.core.state import (
    State,
    chain,
    index,
    is_group,
    on_page,
    page_of,
    run_node,
)
from dash_cockpit.core.state import pages as state_pages

if TYPE_CHECKING:
    from dash_cockpit.report import ui

logger = logging.getLogger("dash_cockpit")

#: The formats a report is written in, by extension: their labels.
FORMATS = {"docx": "Word", "pptx": "PowerPoint", "html": "HTML", "pdf": "PDF"}
#: The extensions of a project renderer's file that a report takes as a figure's image.
IMAGES = ("png", "jpg", "jpeg", "svg")

#: A project renderer: ``export_kind -> (file extension, function(table, title) -> bytes)``.
Renderers = Mapping[str, tuple[str, Callable[[Table, str], bytes]]]
#: A project's element kinds in reports: ``kind -> function(element) -> list of
#: dash-reportbuilder elements``.
Kinds = Mapping[str, Callable[[Element], list]]


def formats() -> dict[str, str]:
    """Return the formats a report can be written in here, by extension: Word and PowerPoint when python-docx and python-pptx are installed, HTML, PDF when the ``typst`` command is found."""
    found = {
        "docx": importlib.util.find_spec("docx") is not None,
        "pptx": importlib.util.find_spec("pptx") is not None,
        "html": True,
        "pdf": shutil.which("typst") is not None,
    }
    return {key: label for key, label in FORMATS.items() if found[key]}


def as_backends(backends: object) -> Mapping[str, Backend]:
    """Return backends by id: a mapping of ``Backend`` by id as it is (the shell's, lazy on lookup), else from one backend or a list of them (a ``Lazy`` is loaded)."""
    if isinstance(backends, Mapping) and "id" not in backends:
        return backends
    items = (
        backends
        if isinstance(backends, Sequence) and not isinstance(backends, str)
        else [backends]
    )
    found = {}
    for item in items:
        lazy = as_lazy(item)
        backend = as_backend(cast("Backend | Mapping", lazy.load() if lazy else item))
        found[backend.id] = backend
    return found


def tiles(state: State, page: str | None = None, *, pages: object = None) -> list[str]:
    """Return the ids of a page's tiles in reading order; None: every tile of the state.

    Parameters
    ----------
    state
        The cockpit state.
    page
        The id of a page: an app page's (with ``pages``), its tiles in the order of its
        template's areas; else a top-level group's, its tiles in reading order (with
        the loose tiles on the first page).
    pages
        The app's pages (``core.pages.Page`` or mappings with its keys); None: the
        state's top-level groups.

    Raises ``ValueError`` on a page that is not one of them.
    """
    if page is None:
        return [n["id"] for n in state["nodes"] if not is_group(n)]
    if pages is not None:
        app = as_pages(pages)
        found = next((p for p in app if p.id == page), None)
        if found is None:
            raise ValueError(f"no page {page!r}: one of {[p.id for p in app]}")
        return [node_id for node_id, _ in placed(found, state)]
    known = [p["id"] for p in state_pages(state)]
    if page not in known:
        raise ValueError(f"no page {page!r}: one of {known}")
    nodes = index(state)
    return [i for i in on_page(state, page) if not is_group(nodes[i])]


def recipe(
    state: State,
    backends: object,
    order: Sequence[str] | None = None,
    *,
    page: str | None = None,
    pages: object = None,
    title: str = "Report",
    created: str | None = None,
) -> dict:
    """Return a report recipe: the tiles in order with the pinned state they need.

    Parameters
    ----------
    state
        The cockpit state.
    backends
        The backends by id, one backend, or a list of them.
    order
        The ids of the tiles, in the report's order; None: the tiles of ``page``.
    page
        The page whose tiles a recipe without ``order`` holds (``tiles``); None: every
        tile.
    pages
        The app's pages (``core.pages.Page`` or mappings with its keys); None: the
        state's top-level groups.
    title
        The report's title.
    created
        A time stamp (ISO 8601); None: now, in UTC.

    Raises
    ------
    ValueError
        On a ``page`` that is not one of the pages.
    """
    found = as_backends(backends)
    ids = list(order) if order is not None else tiles(state, page, pages=pages)
    stamp = created or datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    return write_recipe(state, found, ids, title=title, created=stamp)


def read(source: object) -> tuple[dict | None, list[str]]:
    """Return a recipe read with the limits of saved formats (``core.saved.read_recipe``), and notes; None if it cannot be read.

    Parameters
    ----------
    source
        A recipe as a dict, as JSON text or bytes (at most ``MAX_JSON`` bytes), or as a
        link token.
    """
    if isinstance(source, bytes | bytearray):
        if len(source) > MAX_JSON:
            return None, [f"recipe too large (over {MAX_JSON} bytes)"]
        source = bytes(source).decode("utf-8", errors="replace")
    if isinstance(source, str):
        text = source.strip()
        if not text.startswith("{"):
            found, notes = decode_token(text)
            if found is None:
                return None, notes or ["recipe could not be read"]
            return read_recipe(found)
        if len(text) > MAX_JSON:
            return None, [f"recipe too large (over {MAX_JSON} characters)"]
        try:
            source = json.loads(text)
        except (ValueError, RecursionError):
            return None, ["recipe could not be read"]
    return read_recipe(source)


def _title(node: Mapping, backends: Mapping[str, Backend]) -> str:
    if node.get("title"):
        return node["title"]
    backend = backends.get(node.get("backend"))
    view = backend.views.get(node.get("view")) if backend else None
    return view.label if view else str(node.get("view") or node.get("id"))


def _page(state: State, node_id: str) -> str | None:
    """Return the page a tile sits on: its root group, else the first page."""
    nodes, _ = chain(state, node_id)
    root = nodes[0] if nodes else None
    return (
        root["id"]
        if root is not None and is_group(root) and not root.get("parent")
        else page_of(state, None)
    )


def _cell(value: object) -> str:
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return ""
    if isinstance(value, float):
        return format(value, ".6g")
    return str(value)


def _rendered(element: Element, renderers: Renderers, node_id: str) -> bytes | None:
    """Return the image a project renderer draws of a figure's table, or None."""
    renderer = renderers.get(element.get("export_kind", ""))
    data = element.get("table")
    if (
        renderer is None
        or renderer[0].lower() not in IMAGES
        or not isinstance(data, dict)
    ):
        return None
    try:
        return renderer[1](data, str(element.get("title", "")))
    except Exception:
        logger.exception(
            "renderer %s failed: node=%s", element.get("export_kind"), node_id
        )
        return None


def _mapped(
    element: object, renderers: Renderers, node_id: str, kinds: Kinds
) -> tuple[list, str | None]:
    """Return the report elements of one element, and a note when it is skipped."""
    if not isinstance(element, dict):
        return [], "an element that is not a dict skipped"
    # an element as a view returns it: read as a plain mapping, its parts checked here
    kind, data = element.get("kind"), cast("Any", element.get("data"))
    title, caption = element.get("title") or None, element.get("caption") or None
    if isinstance(kind, str) and kind in kinds:
        try:
            found = kinds[kind](cast("Element", element))
        except Exception:
            logger.exception("report element %s failed: node=%s", kind, node_id)
            return [], f"a {kind} could not be written"
        return list(found or []), None
    try:
        if kind == "figure":
            image = _rendered(cast("Element", element), renderers, node_id)
            return [
                FigureElement(figure=data, image=image, title=title, caption=caption)
            ], None
        if kind == "table":
            rows = [[_cell(v) for v in row] for row in data["rows"]]
            return [
                TableElement(
                    [str(c) for c in data["columns"]],
                    rows,
                    title=title,
                    caption=caption,
                )
            ], None
        if kind == "text":
            heading = [HeadingElement(title, level=3)] if title else []
            return [*heading, ParagraphElement(str(data))], None
        if kind == "note":
            return [CaptionElement(str(data))], None
        # a kind of the project's: its table, the data it shows
        found = element.get("table")
        if (
            isinstance(found, dict)
            and isinstance(found.get("columns"), list)
            and isinstance(found.get("rows"), list)
        ):
            rows = [[_cell(v) for v in row] for row in found["rows"]]
            return [
                TableElement(
                    [str(c) for c in found["columns"]],
                    rows,
                    title=title,
                    caption=caption,
                )
            ], None
    except (TypeError, ValueError, KeyError) as error:
        return [], f"a {kind} could not be written ({type(error).__name__})"
    return [], f"an element of kind {kind!r} without a table skipped"


def elements(
    found: dict,
    backends: object,
    *,
    renderers: Renderers | None = None,
    kinds: Kinds | None = None,
) -> tuple[list, list[str]]:
    """Return the report elements of a read recipe: per tile a heading, its view's description and its export elements, each with its ``info`` as text under it, and notes.

    A recipe over several pages gets a heading (level 1) where the page changes. A tile
    that gives only notes (an unknown view, a failure) is left out and named in
    the notes; so is an element that cannot be written. A group's shared step runs once
    per report and values. A container's elements are written in its place, in order
    (``core.elements.flatten``). An element of a kind outside
    ``core.elements.ELEMENT_KINDS`` is written by ``kinds`` when it names the kind, else as its ``table``,
    else skipped with a note.
    """
    known = as_backends(backends)
    # each group's shared step once per report
    memo = Memo()
    state, items, notes = found["state"], [], []
    nodes = index(state)
    tiles_ = [i for i in found["order"] if i in nodes and not is_group(nodes[i])]
    notes += [f"{i}: not a tile, skipped" for i in found["order"] if i not in tiles_]
    on = {i: _page(state, i) for i in tiles_}
    several, current = len(set(on.values())) > 1, None
    for node_id in tiles_:
        node = nodes[node_id]
        if several and on[node_id] != current:
            current = on[node_id]
            items.append(
                HeadingElement(
                    _title(nodes[current], known) if current in nodes else "Tiles",
                    level=1,
                )
            )
        name = _title(node, known)
        result = run_node(state, node_id, known, export=True, memo=memo)
        if all(isinstance(e, dict) and e.get("kind") == "note" for e in result):
            notes.append(
                f"{name}: "
                + ("; ".join(str(e.get("data")) for e in result) or "nothing to show")
            )
            continue
        items.append(HeadingElement(name, level=2))
        # the view's description under its heading, for the reader
        backend = known.get(node.get("backend"))
        view = backend.views.get(node.get("view")) if backend is not None else None
        if view is not None and view.description:
            items.append(ParagraphElement(view.description))
        # a container's elements, in order (a project kind of its name stays whole)
        for element in flatten(result, kinds=kinds or {}):
            if isinstance(element, dict) and element.get("title") == name:
                element = {
                    k: v for k, v in element.items() if k != "title"
                }  # said by the heading
            mapped, problem = _mapped(element, renderers or {}, node_id, kinds or {})
            items += mapped
            # an element's info as text under it (the screen's (i))
            info = element.get("info") if isinstance(element, dict) else None
            if mapped and isinstance(info, str) and info:
                items.append(ParagraphElement(info))
            if problem:
                notes.append(f"{name}: {problem}")
    return items, notes


def _backend(
    fmt: str, title: str, template: object
) -> DocxBackend | PptxBackend | HtmlBackend | TypstBackend:
    # the template's type is the format's: dash-reportbuilder checks it
    chosen = cast("Any", template)
    if fmt == "docx":
        return DocxBackend(template=chosen, title=title)
    if fmt == "pptx":
        return PptxBackend(template=chosen)
    if fmt == "html":
        return HtmlBackend(template=chosen, title=title)
    return TypstBackend(template=chosen, title=title)


def build_report(
    source: object,
    backends: object,
    *,
    fmt: str = "docx",
    renderers: Renderers | None = None,
    kinds: Kinds | None = None,
    template: object = None,
) -> bytes:
    """Return a report as the bytes of a file: each tile of the recipe run for export, in order; the tiles that could not be shown listed in a note at the end.

    Parameters
    ----------
    source
        A recipe (``recipe``), or one to read (``read``: JSON text or bytes, a link
        token); it is always read with the limits of saved formats.
    backends
        The backends by id, one backend, or a list of them.
    fmt
        One of ``FORMATS``: ``docx``, ``pptx``, ``html``, ``pdf`` (compiled by the
        ``typst`` command).
    renderers
        House-style images of a figure's table by its ``export_kind`` (an extension in
        ``IMAGES``); other figures are drawn by kaleido.
    kinds
        A project's element kinds: ``kind -> function(element) -> list of
        dash-reportbuilder elements``. None: an element of a kind outside ``core.elements.ELEMENT_KINDS`` is
        written as its ``table``.
    template
        The dash-reportbuilder template of the format (``DocxTemplate``, ...); None: the
        default.

    Raises
    ------
    ValueError
        On a recipe that cannot be read or an unknown format.
    """
    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r}: one of {list(FORMATS)}")
    found, read_notes = read(source)
    if found is None:
        raise ValueError("not a recipe: " + "; ".join(read_notes))
    items, notes = elements(found, backends, renderers=renderers, kinds=kinds)
    title = found["title"] or "Report"
    report = Report(title=title)
    if fmt == "pptx":
        report.add(
            HeadingElement(title, level=1)
        )  # the backend writes no title of its own
    for item in items:
        report.add(item)
    notes = read_notes + notes
    if notes:
        report.add(HeadingElement("Notes", level=2))
        for text in notes:
            report.add(ParagraphElement(text))
    with figures.rendering():
        data = report.export(_backend(fmt, title, template))
    return data


def plugin(kinds: Kinds | None = None) -> "ui.Plugin":
    """Return the "Report" dialog over the formats available here, for ``build(report=...)``; ``kinds``: a project's element kinds in reports, as ``build_report`` takes them."""
    from dash_cockpit.report import ui

    return ui.plugin(kinds)
