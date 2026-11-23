"""``build``: a cockpit from backends, a Mantine app with one state store and a fixed set of callbacks."""

import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Protocol

import dash_mantine_components as dmc
from dash import Dash, _dash_renderer, dcc, html

from dash_cockpit.core.backend import Backend, Lazy, as_backend, as_lazy
from dash_cockpit.core.pages import as_pages, as_regions, check_pages
from dash_cockpit.core.saved import read_state
from dash_cockpit.core.state import start_state
from dash_cockpit.kit.renderers import with_kinds
from dash_cockpit.shell import callbacks, frame, grid_hook, reports
from dash_cockpit.shell.backends import Backends
from dash_cockpit.shell.export import Renderers

logger = logging.getLogger("dash_cockpit")

#: The React version Mantine (dash-mantine-components 3) needs.
REACT_VERSION = "19.2.4"
#: The header's choice of where a tile's settings open: a drawer over the page, or
#: docked beside it (the AppShell's aside).
PLACE_CHOICES = [
    {"value": "drawer", "label": "Drawer"},
    {"value": "docked", "label": "Docked"},
]
#: The header's choice of colour scheme: light, dark, or the system's.
SCHEME_CHOICES = [
    {"value": "light", "label": "☀"},
    {"value": "dark", "label": "☾"},
    {"value": "auto", "label": "Auto"},
]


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


def load(backends: object) -> tuple[Backends, dict[str, str]]:
    """Return the backends that could be read, by id (the lazy ones not loaded yet), and a message per one that could not (by its position or id).

    Raises ``ValueError`` on two backends with the same id.
    """
    items = (
        backends
        if isinstance(backends, Sequence) and not isinstance(backends, str | Mapping)
        else [backends]
    )
    found: dict[str, Backend] = {}
    lazy: dict[str, Lazy] = {}
    failures: dict[str, str] = {}
    for i, item in enumerate(items):
        try:
            entry = as_lazy(item) or as_backend(item)
        except Exception as error:
            name = (
                item.get("id")
                if isinstance(item, Mapping)
                else getattr(item, "id", None)
            )
            failures[str(name or i)] = f"{type(error).__name__}: {error}"
            logger.exception("backend %s could not be read", name or i)
            continue
        if entry.id in found or entry.id in lazy:
            raise ValueError(f"two backends with the id {entry.id!r}")
        (lazy if isinstance(entry, Lazy) else found)[entry.id] = entry
    return Backends(found, lazy), failures


def navbar(*, mobile: bool = False, desktop: bool = True) -> dict:
    """Return the AppShell's ``navbar``: open or hidden on small windows (``mobile``), open or a rail of page icons on large ones (``desktop``)."""
    return {
        "width": callbacks.NAVBAR_WIDTH if desktop else callbacks.NAVBAR_RAIL,
        "breakpoint": callbacks.NAVBAR_BREAKPOINT,
        "collapsed": {"mobile": not mobile, "desktop": False},
    }


def content_style(max_width: int | None) -> dict:
    """Return the style of the page's content: at most ``max_width`` pixels wide and centred; None: the full width."""
    if max_width is None:
        return {}
    return {
        "maxWidth": f"{max_width}px",
        "marginLeft": "auto",
        "marginRight": "auto",
        "width": "100%",
    }


def layout(
    title: str,
    failures: Mapping[str, str],
    *,
    report_formats: Mapping[str, str] | None = None,
    max_width: int | None = None,
    presets: PresetsPlugin | None = None,
    page_links: str = "header",
) -> dmc.MantineProvider:
    """Return the app's layout: the stores at the root, the AppShell (header, navbar, main), the settings drawer, the report dialog when ``report_formats`` is given, and the presets dialog when ``presets`` is.

    Parameters
    ----------
    title
        The app's title, in the header.
    failures
        The error of each backend that could not be read, by name; the header names
        them.
    report_formats
        The report formats of the report dialog, label by extension; None: no report
        dialog.
    max_width
        The widest the page's content is drawn, in pixels, centred; None: the full width.
    presets
        The presets plug-in (``presets.plugin``): its ``header()`` in the header, its
        ``dialogs()`` at the root; None: no presets.
    page_links
        Where the page links (``ck-nav``) are drawn: ``"header"`` or ``"sidebar"``
        (above the group controls).
    """
    in_sidebar = page_links == "sidebar"
    links = html.Div(
        id="ck-nav",
        style=(
            {"display": "flex", "flexDirection": "column"}
            if in_sidebar
            else {"display": "flex", "gap": "6px"}
        ),
    )
    unavailable = "; ".join(f"Not available: {k}" for k in failures)
    header = dmc.Group(
        [
            dmc.Group(
                [
                    # the sidebar's: one burger on small windows, one on large (each its own state)
                    # large windows: closed, the sidebar is a rail of page icons
                    dmc.Burger(
                        id="ck-burger-mobile",
                        opened=False,
                        hiddenFrom="sm",
                        size="sm",
                        **{"aria-label": "Sidebar"},
                    ),
                    dmc.Burger(
                        id="ck-burger-desktop",
                        opened=True,
                        visibleFrom="sm",
                        size="sm",
                        **{"aria-label": "Sidebar"},
                    ),
                    dmc.Title(title, order=4),
                    *([] if in_sidebar else [links]),
                ],
                gap="lg",
                wrap="nowrap",
                style={"minWidth": 0, "flexShrink": 0},
            ),
            dmc.Group(
                [
                    dmc.Text(unavailable, id="ck-failures", c="red", size="sm"),
                    dmc.Text(id="ck-notes", c="dimmed", size="sm"),
                    *([reports.button()] if report_formats is not None else []),
                    *(presets.header() if presets is not None else []),
                    dmc.Switch(
                        id="ck-sparse",
                        label="Follow the defaults",
                        size="xs",
                        checked=False,
                    ),
                    dmc.SegmentedControl(
                        id="ck-place-choice",
                        data=PLACE_CHOICES,
                        value="drawer",
                        size="xs",
                        **{"aria-label": "Settings panel"},
                    ),
                    dmc.SegmentedControl(
                        id="ck-scheme-choice",
                        data=SCHEME_CHOICES,
                        value="auto",
                        size="xs",
                        **{"aria-label": "Colour scheme"},
                    ),
                    dcc.Clipboard(
                        id="ck-copy",
                        title="Copy link",
                        style={"cursor": "pointer", "fontSize": "18px"},
                    ),
                    html.A("link", id="ck-link", href="", style={"fontSize": "12px"}),
                ],
                gap="sm",
                # a narrow window scrolls the header's actions sideways, never wraps them
                wrap="nowrap",
                style={"minWidth": 0, "overflowX": "auto"},
            ),
        ],
        h="100%",
        px="md",
        justify="space-between",
        wrap="nowrap",
    )
    shell = dmc.AppShell(
        [
            dmc.AppShellHeader(header),
            # the navbar scrolls: a group's controls may be longer than the window
            # open: the links and controls; a rail (narrow): the page icons
            dmc.AppShellNavbar(
                [
                    html.Div(
                        [*([links] if in_sidebar else []), html.Div(id="ck-navbar")],
                        className="ck-wide",
                        style={"padding": "var(--mantine-spacing-md)"},
                    ),
                    html.Div(id="ck-nav-rail", className="ck-narrow"),
                ],
                className="ck-navbar-shell",
                style={"overflowY": "auto"},
            ),
            dmc.AppShellMain(html.Div(id="ck-main", style=content_style(max_width))),
            # the settings docked beside the page (``ck-place``: "docked"): open, or a
            # rail whose gear opens them again; collapsed in the drawer's place
            dmc.AppShellAside(
                [
                    html.Div(
                        html.Div(
                            dmc.ActionIcon("⚙", id="ck-aside-open", n_clicks=0, variant="subtle", color="gray", **{"aria-label": "Open settings"}),
                            style={"display": "flex", "justifyContent": "center", "paddingTop": "8px"},
                        ),
                        id="ck-aside-rail", style=callbacks.HIDDEN,
                    ),
                    html.Div(
                        html.Div(
                            [
                                dmc.Group(
                                    [dmc.Text(id="ck-aside-title", fw=600), dmc.ActionIcon("»", id="ck-aside-close", n_clicks=0, variant="subtle", color="gray", size="sm", **{"aria-label": "Collapse settings"})],
                                    justify="space-between", wrap="nowrap", mb="sm",
                                ),
                                html.Div(id="ck-aside-body"),
                            ],
                            style={"padding": "var(--mantine-spacing-md)"},
                        ),
                        id="ck-aside-panel", style=callbacks.SHOWN,
                    ),
                ],
                style={"overflowY": "auto"},
            ),
        ],
        header={"height": 56},
        navbar=navbar(),
        aside=callbacks.aside(False),
        padding="md",
        id="ck-appshell",
    )  # fmt: skip
    drawer = dmc.Drawer(
        html.Div(id="ck-drawer-body"),
        id="ck-drawer",
        title="",
        opened=False,
        position="right",
        size="md",
    )
    # one dialog for every tile's "About"
    about = dmc.Modal(
        html.Div(id="ck-about-body"),
        id="ck-about",
        title="",
        opened=False,
        centered=True,
        size="md",
    )
    stores = [
        dcc.Location(id="ck-url", refresh=False),
        dcc.Store(id="ck-state"),
        dcc.Store(id="ck-open"),
        dcc.Store(id="ck-rev", data=0),
        dcc.Store(id="ck-drawn"),
        # the last zoom or pan of a figure; the tile whose slider is held
        dcc.Store(id="ck-relayout"),
        dcc.Store(id="ck-live"),
        # each tile's measured width (node -> pixels, in steps): UI state, never in links
        dcc.Store(id="ck-width"),
        # the colour scheme chosen in this browser (None: the system's), and the one in force
        dcc.Store(id="ck-scheme", storage_type="local"),
        dcc.Store(id="ck-theme"),
        # the sidebar open or not, on small and large windows, in this browser
        dcc.Store(id="ck-sidebar", storage_type="local"),
        # where a tile's settings open in this browser: "drawer" (None) or "docked"
        dcc.Store(id="ck-place", storage_type="local"),
        dcc.Download(id="ck-download"),
    ]
    if report_formats is not None:
        stores.append(dcc.Download(id="ck-report-file"))
        drawer = [drawer, reports.dialog(report_formats)]
    dialogs = presets.dialogs() if presets is not None else []
    return dmc.MantineProvider(
        [
            *stores,
            shell,
            *(drawer if isinstance(drawer, list) else [drawer]),
            about,
            *dialogs,
        ],
        id="ck-provider",
        forceColorScheme="light",
    )


def build(
    backends: object,
    *,
    title: str,
    start: dict | None = None,
    renderers: Renderers | None = None,
    elements: Mapping[str, Callable] | None = None,
    max_width: int | None = 1600,
    pages: object = None,
    grid: Sequence[str] = (),
    presets: PresetsPlugin | None = None,
    page_links: str = "header",
    regions: Mapping[str, str] | None = None,
) -> Dash:
    """Return a cockpit: a Dash app showing the backends' views, each tile's values from the groups it sits in.

    Parameters
    ----------
    backends
        A backend (a ``Backend`` or a mapping with the same keys), or a list of them.
        One that cannot be read is named in the header; the rest runs. A ``Lazy`` (or a
        mapping with ``id``, ``load`` and ``title``) is made on the first visit of a
        page that needs it; one that fails there draws a note.
    title
        The app's title.
    start
        The state the app opens with when the address carries no link (read with the
        limits of saved states). None: per backend, a node of its first group with one
        tile per view (which loads the lazy backends here).
    renderers
        House-style files for downloads: ``export_kind -> (extension, function(table,
        title) -> bytes)``; one whose extension is an image (png, jpg, svg) also draws
        the figures of reports.
    elements
        A project's element kinds: ``kind -> function(element, id) -> component``,
        merged over the kit's renderers (a kind of the kit is replaced). A kind no
        renderer knows draws a note.
    max_width
        The widest the page's content is drawn, in pixels (at least 320), centred on a
        wider window; None: the full width.

    pages
        The app's pages (``core.pages.Page`` or mappings with its keys: ``id``,
        ``label``, ``template``, ``place``), in order: each a layout template and the
        tiles of the start state placed in its areas; the path ``/<id>`` and a link's
        ``page`` name one. None: the start state's top-level groups.
    grid
        The pages drawn in the optional layout grid (extra ``grid``): app page ids, or
        with no ``pages`` top-level group node ids. Their tiles are moved and resized
        after "Edit layout", their places kept in links (the tiles' ``pos``); without
        the plug-in, drawn as usual under a note.
    presets
        The optional presets plug-in, ``dash_cockpit.presets.plugin(store)``: a header
        button opens a dialog that saves the state (pinned) under a name, and lists,
        loads and deletes the store's presets. None: no presets.
    page_links
        Where the page links are drawn: ``"header"``, badges beside the title, or
        ``"sidebar"``, a column of links above the group controls.
    regions
        Groups placed by the app, group node id of the start state -> region
        (``core.pages.REGIONS``): their controls show there on every page, in this
        order, even on a page that places none of their tiles. ``"left"``: the
        sidebar, above the page's own groups. A link that drops one names it there.
        None: none.

    Raises ``ValueError`` on an element kind that is not a name with a function, a
    ``max_width`` that is neither None nor a number of pixels, or pages that cannot be
    read or place a node the start state lacks (or a group), or a ``grid`` that names
    no app page, or ``presets`` that is not a plug-in (``header``, ``dialogs``,
    ``register``), a ``page_links`` other than "header" or "sidebar", or
    ``regions`` that name a node the start state lacks, a tile, or an unknown region.
    """
    if max_width is not None and (
        isinstance(max_width, bool) or not isinstance(max_width, int) or max_width < 320
    ):
        raise ValueError(
            f"max_width is None or pixels, at least 320, not {max_width!r}"
        )
    kinds = with_kinds(elements)
    found, failures = load(backends)
    if start is None:
        initial = start_state(found.loaded())
    else:
        initial, notes = read_state(start)
        if initial is None:
            raise ValueError(f"start is not a state: {notes}")
    app_pages = as_pages(pages) if pages is not None else ()
    if problems := check_pages(app_pages, initial):
        raise ValueError(f"pages: {problems}")
    if isinstance(grid, str) or not all(isinstance(g, str) for g in grid):
        raise ValueError(f"grid is a list of page ids, not {grid!r}")
    if app_pages and (unknown := set(grid) - {p.id for p in app_pages}):
        raise ValueError(f"grid: no page {sorted(unknown)}")
    if page_links not in ("header", "sidebar"):
        raise ValueError(f"page_links is 'header' or 'sidebar', not {page_links!r}")
    placed_groups = as_regions(regions, initial)
    if presets is not None and not all(
        callable(getattr(presets, a, None)) for a in ("header", "dialogs", "register")
    ):
        raise ValueError(
            f"presets is dash_cockpit.presets.plugin(store), not {presets!r}"
        )
    plugin = grid_hook.plugin() if grid else None
    # Mantine 9 (dash-mantine-components 3) runs on React 19
    _dash_renderer._set_react_version(REACT_VERSION)
    app = Dash(__name__, title=title, suppress_callback_exceptions=True)
    # the tile widths (``span``): column spans of the grid; the tiles' measured widths
    head = frame.STYLE + frame.WIDTH_SCRIPT + (plugin.draw.STYLE if plugin else "")
    app.index_string = app.index_string.replace("</head>", head + "</head>")
    # the "Report" action, when dash-reportbuilder is installed (extra "report")
    report_formats = reports.available()
    app.layout = layout(
        title,
        failures,
        report_formats=report_formats,
        max_width=max_width,
        presets=presets,
        page_links=page_links,
    )
    callbacks.register(
        app,
        found,
        initial,
        renderers=renderers or {},
        elements=kinds,
        report_dialog=report_formats is not None,
        pages=app_pages,
        grid=frozenset(grid),
        page_links=page_links,
        regions=placed_groups,
    )
    if plugin is not None:
        plugin.draw.register(app)
    if presets is not None:
        presets.register(app, found)
    return app
