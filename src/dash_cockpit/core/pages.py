"""Pages fixed by the app: each a layout template and the tiles placed in its areas, by node id.

Pages decide placement, groups decide sharing: the state and the saved formats do not
know the pages. A tile node may be placed on several pages; it shows the same values on
each. Without pages, the pages are the state's top-level groups (``core.state.pages``).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from dash_cockpit.core.backend import AREA, ID, template_of
from dash_cockpit.core.state import State, chain, index, is_group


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
    """

    id: str
    label: str
    template: Sequence[Sequence[str]]
    place: Mapping[str, str] = field(default_factory=dict)
    group: str | None = None


def _get(obj: object, name: str, fallback: object = None) -> object:
    if isinstance(obj, Mapping):
        return obj.get(name, fallback)
    return getattr(obj, name, fallback)


def as_pages(raw: object) -> tuple[Page, ...]:
    """Return pages from ``Page`` objects or mappings with the same keys, the template as a tuple of rows of names.

    Raises ``ValueError`` on an id that does not match ``ID`` or is used twice, a
    template that is not a rectangle of names, a node id that does not match ``ID``, an
    area the template lacks, or two tiles in one area.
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
            )
        )
    return tuple(found)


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


def page_of(pages: Sequence[Page], pathname: str | None) -> Page | None:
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


#: The regions a group's controls may be placed in, on every page: ``"left"``, the
#: sidebar above the page's own groups. Later regions (a bar above the tiles, the
#: right) join this tuple; ``as_regions`` and its callers keep their shape.
REGIONS = ("left",)


def as_regions(raw: object, state: State) -> dict[str, str]:
    """Return the app's placed groups, group node id -> region, in the order given: the groups whose controls show in that region on every page.

    The node ids are those of the app's start state, as in ``Page.place``. Raises
    ``ValueError`` on a value that is not a mapping, a node the state lacks, a tile, or
    a region not in ``REGIONS``.
    """
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise ValueError(
            f"regions is a mapping of group node id -> region, not {raw!r}"
        )
    nodes = index(state)
    problems = []
    for node_id, region in raw.items():
        if node_id not in nodes:
            problems.append(f"no node {node_id!r}")
        elif not is_group(nodes[node_id]):
            problems.append(f"{node_id!r} is a tile, not a group")
        if region not in REGIONS:
            problems.append(f"{node_id!r}: region {region!r} is not one of {REGIONS}")
    if problems:
        raise ValueError(f"regions: {problems}")
    return dict(raw)


def in_region(regions: Mapping[str, str], region: str) -> list[str]:
    """Return the group node ids placed in a region, in the order given."""
    return [n for n, r in regions.items() if r == region]
