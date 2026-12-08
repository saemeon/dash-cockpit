"""The app's options: what ``build`` takes beside the backends and the start state, read and checked once into a frozen ``Options``."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from dash_cockpit.core.pages import Page, as_pages, check_pages
from dash_cockpit.core.state import State
from dash_cockpit.kit.renderers import RENDERERS, with_kinds
from dash_cockpit.shell.export import Exporters
from dash_cockpit.shell.plugins import GridPlugin, Plugin, check
from dash_cockpit.shell.regions import as_collapsed, as_regions, in_region

#: Where the page links are drawn.
PAGE_LINKS = ("header", "sidebar")
#: The narrowest ``max_width`` in pixels.
MIN_WIDTH = 320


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
    collapsed
        The regions that start collapsed (``shell.regions.COLLAPSIBLE``).
    exporters
        House-style files for downloads, by export kind.
    elements
        The renderer of each element kind (the kit's, with the project's).
    grid
        The layout grid plug-in; None: no page in the grid.
    report
        The report plug-in; None: no report dialog.
    presets
        The presets plug-in; None: no presets.
    palette
        The command palette plug-in; None: no palette.
    """

    title: str
    max_width: int | None = 1600
    page_links: str = "header"
    pages: tuple[Page, ...] = ()
    regions: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    collapsed: frozenset[str] = frozenset()
    exporters: Exporters = field(default_factory=lambda: MappingProxyType({}))
    elements: Mapping[str, Callable] = field(default_factory=lambda: RENDERERS)
    grid: GridPlugin | None = None
    report: Plugin | None = None
    presets: Plugin | None = None
    palette: Plugin | None = None

    @property
    def plugins(self) -> tuple[Plugin, ...]:
        """Return the plug-ins in the order their parts are drawn: grid, report, presets, palette."""
        found = (self.grid, self.report, self.presets, self.palette)
        return tuple(p for p in found if p is not None)

    def in_region(self, region: str) -> tuple[str, ...]:
        """Return the group node ids placed in a region, in the order given."""
        return tuple(in_region(self.regions, region))

    def in_grid(self, page: str | None) -> GridPlugin | None:
        """Return the grid plug-in if it draws a page, else None."""
        return self.grid if self.grid is not None and page in self.grid.pages else None


def options(
    start: State,
    *,
    title: str,
    exporters: Exporters | None = None,
    elements: Mapping[str, Callable] | None = None,
    max_width: int | None = 1600,
    pages: object = None,
    grid: GridPlugin | None = None,
    report: Plugin | None = None,
    presets: Plugin | None = None,
    palette: Plugin | None = None,
    page_links: str = "header",
    regions: Mapping[str, str] | None = None,
    collapsed: object = None,
) -> Options:
    """Return the options of ``build``, read and checked against the start state.

    The parameters are those of ``build``; ``start`` is the state the app opens with.

    Raises ``ValueError`` on an element kind that is not a name with a function, a
    ``max_width`` that is neither None nor a number of pixels, pages that cannot be
    read or place a node the start state lacks (or a group), a ``grid``, ``report``,
    ``presets`` or ``palette`` that is not a plug-in (``shell.plugins``), a grid page that is no app
    page, a ``page_links`` not in ``PAGE_LINKS``, or ``regions`` that name a node the
    start state lacks, a tile, or an unknown region, or ``collapsed`` that is not a list
    of collapsible regions.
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
    if grid is not None:
        check("grid", grid, extra=("pages", "unavailable", "draw"))
        if app_pages and (unknown := set(grid.pages) - {p.id for p in app_pages}):
            raise ValueError(f"grid: no page {sorted(unknown)}")
    if report is not None:
        check("report", report)
    if presets is not None:
        check("presets", presets)
    if palette is not None:
        check("palette", palette)
    if page_links not in PAGE_LINKS:
        raise ValueError(f"page_links is 'header' or 'sidebar', not {page_links!r}")
    placed = as_regions(regions, start)
    shut = as_collapsed(collapsed)
    found = Options(
        title=title,
        max_width=max_width,
        page_links=page_links,
        pages=app_pages,
        regions=MappingProxyType(dict(placed)),
        collapsed=shut,
        exporters=MappingProxyType(dict(exporters or {})),
        elements=kinds,
        grid=grid,
        report=report,
        presets=presets,
        palette=palette,
    )
    return found
