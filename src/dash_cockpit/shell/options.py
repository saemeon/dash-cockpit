"""The app's options: what ``build`` takes beside the backends and the start state, read and checked once into a frozen ``Options``."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Protocol

from dash import Dash

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.pages import Page, as_pages, as_regions, check_pages
from dash_cockpit.core.state import State
from dash_cockpit.kit.renderers import RENDERERS, with_kinds
from dash_cockpit.shell.export import Renderers

#: Where the page links are drawn.
PAGE_LINKS = ("header", "sidebar")
#: The narrowest ``max_width`` in pixels.
MIN_WIDTH = 320


class PresetsPlugin(Protocol):
    """What ``build(presets=...)`` takes (``dash_cockpit.presets.plugin``): components for the header and the layout's root, and their callbacks."""

    def header(self) -> list:
        """Return the header's components."""
        ...

    def dialogs(self) -> list:
        """Return the dialogs at the layout's root."""
        ...

    def register(self, app: Dash, backends: Mapping[str, Backend]) -> None:
        """Register the callbacks."""
        ...


@dataclass(frozen=True)
class Options:
    """The app's options, checked (``options``).

    Parameters
    ----------
    title
        The app's title.
    max_width
        The widest the page's content is drawn, in pixels; None: the full width.
    page_links
        Where the page links are drawn: ``"header"`` or ``"sidebar"``.
    pages
        The app's pages; empty: the state's top-level groups.
    regions
        Groups placed by the app, group node id -> region.
    grid
        The pages drawn in the optional layout grid.
    renderers
        House-style files for downloads, by export kind.
    elements
        The renderer of each element kind (the kit's, with the project's).
    presets
        The presets plug-in; None: no presets.
    report_formats
        The report formats, label by extension; None: no report dialog.
    """

    title: str
    max_width: int | None = 1600
    page_links: str = "header"
    pages: tuple[Page, ...] = ()
    regions: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    grid: frozenset[str] = frozenset()
    renderers: Renderers = field(default_factory=lambda: MappingProxyType({}))
    elements: Mapping[str, Callable] = RENDERERS
    presets: PresetsPlugin | None = None
    report_formats: Mapping[str, str] | None = None


def options(
    start: State,
    *,
    title: str,
    renderers: Renderers | None = None,
    elements: Mapping[str, Callable] | None = None,
    max_width: int | None = 1600,
    pages: object = None,
    grid: Sequence[str] = (),
    presets: PresetsPlugin | None = None,
    page_links: str = "header",
    regions: Mapping[str, str] | None = None,
    report_formats: Mapping[str, str] | None = None,
) -> Options:
    """Return the options of ``build``, read and checked against the start state.

    The parameters are those of ``build``; ``start`` is the state the app opens with,
    and ``report_formats`` the formats of the report dialog (None: none).

    Raises ``ValueError`` on an element kind that is not a name with a function, a
    ``max_width`` that is neither None nor a number of pixels, pages that cannot be
    read or place a node the start state lacks (or a group), a ``grid`` that names no
    app page, ``presets`` that is not a plug-in, a ``page_links`` not in
    ``PAGE_LINKS``, or ``regions`` that name a node the start state lacks, a tile, or
    an unknown region.
    """
    if max_width is not None and (
        isinstance(max_width, bool)
        or not isinstance(max_width, int)
        or max_width < MIN_WIDTH
    ):
        raise ValueError(
            f"max_width is None or pixels, at least {MIN_WIDTH}, not {max_width!r}"
        )
    kinds = with_kinds(elements)
    app_pages = as_pages(pages) if pages is not None else ()
    if problems := check_pages(app_pages, start):
        raise ValueError(f"pages: {problems}")
    if isinstance(grid, str) or not all(isinstance(g, str) for g in grid):
        raise ValueError(f"grid is a list of page ids, not {grid!r}")
    if app_pages and (unknown := set(grid) - {p.id for p in app_pages}):
        raise ValueError(f"grid: no page {sorted(unknown)}")
    if page_links not in PAGE_LINKS:
        raise ValueError(f"page_links is 'header' or 'sidebar', not {page_links!r}")
    placed = as_regions(regions, start)
    if presets is not None and not all(
        callable(getattr(presets, a, None)) for a in ("header", "dialogs", "register")
    ):
        raise ValueError(
            f"presets is dash_cockpit.presets.plugin(store), not {presets!r}"
        )
    found = Options(
        title=title,
        max_width=max_width,
        page_links=page_links,
        pages=app_pages,
        regions=MappingProxyType(dict(placed)),
        grid=frozenset(grid),
        renderers=MappingProxyType(dict(renderers or {})),
        elements=kinds,
        presets=presets,
        report_formats=(
            MappingProxyType(dict(report_formats))
            if report_formats is not None
            else None
        ),
    )
    return found
