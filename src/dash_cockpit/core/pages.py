"""Pages fixed by the app: each a layout template and the tiles placed in its areas, by node id.

Pages decide placement, groups decide sharing: the state and the saved formats do not
know the pages. A tile node may be placed on several pages; it shows the same values on
each. Without pages, the pages are the state's top-level groups (``core.state.pages``).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from dash_cockpit.core.backend import AREA, ID, template_of
from dash_cockpit.core.state import State, chain, index, is_group

#: The most characters (code points) of a page's icon: a short text or an emoji, which
#: may be several code points (a flag, a skin tone).
ICON_SIZE = 8


@dataclass(frozen=True)
class Page:
    """A page: a layout template and the tiles placed in its areas.

    Parameters
    ----------
    id
        Its id (``ID``): the path ``/<id>`` and a link's ``page``.
    label
        Its name in the header's page links.
    template
        Rows of area names, as a group's layout template (CSS ``grid-template-areas``;
        ``.`` an empty cell, each area a rectangle), a row a list of names or one
        string of them.
    place
        The tiles by node id (ids of the app's start state), each in an area of the
        template; one tile per area.
    group
        The group node the page draws (its tiles, its layout template, its nested
        groups), with no template and no place: the pages of an app without app pages,
        one per top-level group, made by the shell. None: an app page.
    icon
        Its icon in the sidebar's rail: a short text or an emoji, at most
        ``ICON_SIZE`` characters. None: the first letters of its label.
    """

    id: str
    label: str
    template: Sequence[Sequence[str]]
    place: Mapping[str, str] = field(default_factory=dict)
    group: str | None = None
    icon: str | None = None


def _get(obj: object, name: str, fallback: object = None) -> object:
    if isinstance(obj, Mapping):
        return obj.get(name, fallback)
    return getattr(obj, name, fallback)


def as_pages(raw: object) -> tuple[Page, ...]:
    """Return pages from ``Page`` objects or mappings with the same keys, the template as a tuple of rows of names.

    Raises ``ValueError`` on an id that does not match ``ID`` or is used twice, a
    template that is not a rectangle of names, a node id that does not match ``ID``, an
    area the template lacks, two tiles in one area, or an icon that is not a text of
    one to ``ICON_SIZE`` characters.
    """
    if isinstance(raw, str | Mapping) or not isinstance(raw, Sequence):
        raise ValueError("pages is a list of pages")
    found: list[Page] = []
    for item in raw:
        page_id, label = _get(item, "id"), _get(item, "label")
        if not isinstance(page_id, str) or not ID.match(page_id):
            raise ValueError(f"page id {page_id!r} does not match {ID.pattern}")
        if page_id in {p.id for p in found}:
            raise ValueError(f"page id {page_id!r} used twice")
        template = template_of(f"page {page_id!r}", _get(item, "template"))
        areas = {c for row in template for c in row} - {"."}
        place = _get(item, "place") or {}
        if not isinstance(place, Mapping):
            raise ValueError(
                f"page {page_id!r}: 'place' is a mapping of node id -> area"
            )
        for node_id, area in place.items():
            if not isinstance(node_id, str) or not ID.match(node_id):
                raise ValueError(
                    f"page {page_id!r}: node id {node_id!r} does not match {ID.pattern}"
                )
            if not isinstance(area, str) or not AREA.match(area) or area not in areas:
                raise ValueError(
                    f"page {page_id!r}: {node_id!r} placed in {area!r}, not an area of its template"
                )
        if len(set(place.values())) < len(place):
            raise ValueError(f"page {page_id!r}: two tiles in one area")
        found.append(
            Page(
                id=page_id,
                label=str(label or page_id),
                template=template,
                place=dict(place),
                icon=_icon(page_id, _get(item, "icon")),
            )
        )
    return tuple(found)


def _icon(page_id: str, raw: object) -> str | None:
    """Return a page's icon without the spaces around it; raise ``ValueError`` on one that is not a text of one to ``ICON_SIZE`` characters."""
    if raw is None:
        return None
    icon = raw.strip() if isinstance(raw, str) else ""
    if not 0 < len(icon) <= ICON_SIZE:
        raise ValueError(
            f"page {page_id!r}: icon {raw!r} is not a text of 1 to {ICON_SIZE} characters"
        )
    return icon


def check_pages(pages: Sequence[Page], state: State) -> list[str]:
    """Return the problems of pages against a state: a placed node the state lacks, or one that is a group."""
    nodes = index(state)
    problems = []
    for page in pages:
        for node_id in page.place:
            if node_id not in nodes:
                problems.append(f"page {page.id!r}: no node {node_id!r}")
            elif is_group(nodes[node_id]):
                problems.append(f"page {page.id!r}: {node_id!r} is a group, not a tile")
    return problems


def page_by_path(pages: Sequence[Page], pathname: str | None) -> Page | None:
    """Return the page a path shows: ``/<page id>``, else the first (None: no pages)."""
    wanted = (pathname or "").strip("/")
    return next((p for p in pages if p.id == wanted), pages[0] if pages else None)


def placed(page: Page, state: State) -> list[tuple[str, str]]:
    """Return ``(node id, area)`` of the page's tiles that the state holds, in the order of the template's areas (the order of one column)."""
    nodes = index(state)
    order = list(dict.fromkeys(c for row in page.template for c in row if c != "."))
    by_area = {
        area: node_id
        for node_id, area in page.place.items()
        if node_id in nodes and not is_group(nodes[node_id])
    }
    return [(by_area[a], a) for a in order if a in by_area]


def missing(page: Page, state: State) -> list[str]:
    """Return the page's node ids that the state lacks (a link renamed or dropped them)."""
    nodes = index(state)
    return [n for n in page.place if n not in nodes]


def unplaced(pages: Sequence[Page], state: State) -> list[str]:
    """Return the ids of the state's tiles that no page places, in reading order."""
    taken = {n for p in pages for n in p.place}
    return [n["id"] for n in state["nodes"] if not is_group(n) and n["id"] not in taken]


def page_groups(state: State, node_ids: Sequence[str]) -> list[str]:
    """Return the group nodes in the chains of these tiles, each once, in reading order: the groups whose controls a page shows."""
    found: set[str] = set()
    for node_id in node_ids:
        nodes, _ = chain(state, node_id)
        found |= {n["id"] for n in nodes[:-1] if is_group(n)}
    return [n["id"] for n in state["nodes"] if n["id"] in found]
