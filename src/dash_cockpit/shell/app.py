"""``build``: a cockpit from backends, a Mantine app with one state store and a fixed set of callbacks."""

import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any, cast

import dash_mantine_components as dmc
from dash import Dash, _dash_renderer, dcc, html

from dash_cockpit.core.backend import Backend, Lazy, as_backend, as_lazy
from dash_cockpit.core.saved import read_state
from dash_cockpit.core.state import start_state
from dash_cockpit.shell import callbacks, clientside, nav, panels, style, tile
from dash_cockpit.shell.backends import Backends
from dash_cockpit.shell.context import Cockpit
from dash_cockpit.shell.export import Exporters
from dash_cockpit.shell.options import Options, options
from dash_cockpit.shell.plugins import GridPlugin, Plugin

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
            entry = as_lazy(item) or as_backend(cast("Backend | Mapping", item))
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
        if isinstance(entry, Lazy):
            lazy[entry.id] = entry
        else:
            found[entry.id] = entry
    return Backends(found, lazy), failures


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


def layout(options: Options, failures: Mapping[str, str]) -> dmc.MantineProvider:
    """Return the app's layout: the stores at the root, the AppShell (header, navbar, main), the settings drawer and the about dialog, and the plug-ins' header parts and dialogs.

    Parameters
    ----------
    options
        The app's options (``shell.options.options``).
    failures
        The error of each backend that could not be read, by name; the header names
        them.
    """
    title = options.title
    top, bottom, right = (
        bool(options.in_region(r)) for r in ("top", "bottom", "right")
    )
    shut = options.collapsed
    in_sidebar = options.page_links == "sidebar"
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
                    # small windows: a burger opens the sidebar over the page; large
                    # windows: the layout icon below (each its own state)
                    dmc.Burger(
                        id="ck-burger-mobile",
                        opened=False,
                        hiddenFrom="sm",
                        size="sm",
                        **{"aria-label": "Sidebar"},
                    ),
                    # large windows: the sidebar's layout icon, like VS Code's, on the
                    # side of the panel it toggles (the rail of page icons stays);
                    # filled while open, hidden on a page with an empty panel
                    dmc.ActionIcon(
                        html.Span(
                            id="ck-ico-left",
                            className="ck-ico ck-ico-left ck-on",
                            title="Toggle sidebar",
                        ),
                        id="ck-toggle-left",
                        n_clicks=0,
                        variant="subtle",
                        color="gray",
                        visibleFrom="sm",
                        **{"aria-label": "Toggle sidebar"},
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
                    *(part for p in options.plugins for part in p.header()),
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
                    # the bottom panel's icon, where the app places groups there
                    *(
                        [
                            dmc.ActionIcon(
                                html.Span(
                                    id="ck-ico-bottom",
                                    className="ck-ico ck-ico-bottom"
                                    + ("" if "bottom" in shut else " ck-on"),
                                    title="Toggle panel",
                                ),
                                id="ck-toggle-bottom",
                                n_clicks=0,
                                variant="subtle",
                                color="gray",
                                **{"aria-label": "Toggle panel"},
                            )
                        ]
                        if bottom
                        else []
                    ),
                    # the settings' layout icon at the header's right end
                    dmc.ActionIcon(
                        html.Span(
                            id="ck-ico-right",
                            className="ck-ico ck-ico-right",
                            title="Toggle settings",
                        ),
                        id="ck-toggle-right",
                        n_clicks=0,
                        variant="subtle",
                        color="gray",
                        **{"aria-label": "Toggle settings"},
                    ),
                ],
                id="ck-header-actions",
                className="ck-header-actions",
                gap="sm",
                # a narrow window: the plug-ins' buttons as icons (``style.HEADER_COMPACT``),
                # then the actions scroll sideways; never wrapped, never shrunk
                wrap="nowrap",
                style={"minWidth": 0, "overflowX": "auto"},
            ),
        ],
        h="100%",
        px="md",
        justify="space-between",
        wrap="nowrap",
    )
    # the footer only where the app places groups in the bottom region
    slots: dict[str, Any] = (
        {"footer": {"height": panels.BOTTOM_HEIGHT, "collapsed": "bottom" in shut}}
        if bottom
        else {}
    )
    shell = dmc.AppShell(
        [
            dmc.AppShellHeader(header),
            # large windows: the rail of page icons always, the panel beside it (open)
            # or not (folded: the navbar is the rail's width, CSS hides the panel);
            # small windows: no rail, the panel is the whole sidebar. The panel
            # scrolls: a group's controls may be longer than the window
            dmc.AppShellNavbar(
                [
                    dmc.Box(id="ck-nav-rail", className="ck-nav-rail", visibleFrom="sm"),
                    html.Div(
                        [
                            # the named page links only where no rail shows
                            *([dmc.Box(links, hiddenFrom="sm")] if in_sidebar else []),
                            html.Div(id="ck-navbar"),
                        ],
                        className="ck-wide ck-nav-panel",
                    ),
                ],
                className="ck-navbar-shell",
                style={"flexDirection": "row"},
            ),
            dmc.AppShellMain(
                [
                    # the top region: a band above the page's tiles
                    *([html.Div(id="ck-top", className="ck-band ck-region-top", style=content_style(options.max_width))] if top else []),
                    html.Div(id="ck-main", style=content_style(options.max_width)),
                ]
            ),
            # the bottom region: a panel under the page that the header's icon collapses
            *([dmc.AppShellFooter(html.Div(id="ck-bottom", className="ck-region-bottom"), style={"overflowY": "auto"})] if bottom else []),
            # the settings docked beside the page (``ck-place``: "docked"): open, or a
            # rail whose gear opens them again; collapsed in the drawer's place. With a
            # right region, its groups above them; the aside folds to a rail, never shut
            dmc.AppShellAside(
                [
                    *([html.Div(
                        [
                            dmc.Group(
                                [dmc.Text(""), dmc.ActionIcon("»", id="ck-aside-fold", n_clicks=0, variant="subtle", color="gray", size="sm", **{"aria-label": "Collapse the right side"})],
                                justify="space-between", wrap="nowrap",
                            ),
                            html.Div(id="ck-right"),
                        ],
                        className="ck-wide",
                        style={"padding": "var(--mantine-spacing-md) var(--mantine-spacing-md) 0"},
                    )] if right else []),
                    html.Div(
                        html.Div(
                            dmc.ActionIcon(tile.icon("settings"), id="ck-aside-open", n_clicks=0, variant="subtle", color="gray", **{"aria-label": "Open settings"}),
                            style={"display": "flex", "justifyContent": "center", "paddingTop": "8px"},
                        ),
                        id="ck-aside-rail", style=panels.SHOWN if right and "right" in shut else panels.HIDDEN,
                    ),
                    html.Div(
                        html.Div(
                            [
                                dmc.Group(
                                    [dmc.Text(id="ck-aside-title", fw=600), dmc.ActionIcon("\u00d7" if right else "»", id="ck-aside-close", n_clicks=0, variant="subtle", color="gray", size="sm", **{"aria-label": "Close settings" if right else "Collapse settings"})],
                                    justify="space-between", wrap="nowrap", mb="sm",
                                ),
                                html.Div(id="ck-aside-body"),
                            ],
                            style={"padding": "var(--mantine-spacing-md)"},
                        ),
                        id="ck-aside-panel", style=panels.HIDDEN if right else panels.SHOWN,
                    ),
                ],
                className="ck-aside-shell",
                style={"overflowY": "auto"},
            ),
        ],
        header={"height": 56},
        navbar=nav.navbar(desktop="left" not in shut),
        aside=panels.aside_regions("right" not in shut) if right else panels.aside(False),
        **slots,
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
        # where a loaded preset lands: {page, focus, n} (presets, palette)
        dcc.Store(id="ck-landing"),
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
        # the bottom panel open or not, in this browser (None: as the app starts it)
        *([dcc.Store(id="ck-panel", storage_type="local")] if bottom else []),
        dcc.Download(id="ck-download"),
    ]
    dialogs = [part for p in options.plugins for part in p.dialogs()]
    return dmc.MantineProvider(
        [*stores, shell, drawer, about, *dialogs],
        id="ck-provider",
        forceColorScheme="light",
    )


def build(
    backends: object,
    *,
    title: str,
    start: dict | None = None,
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
    exporters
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
        The optional layout grid plug-in, ``dash_cockpit.grid.plugin(pages)`` (extra
        ``grid``): the pages it names (app page ids, or with no ``pages`` top-level
        group node ids) have their tiles moved and resized after "Edit layout", their
        places kept in links (the tiles' ``pos``); without dash-snap-grid, drawn as
        usual under a note. None: no grid.
    report
        The optional report plug-in, ``dash_cockpit.report.plugin()`` (extra
        ``report``): a header button opens a dialog that writes the chosen tiles into
        a Word, PowerPoint, HTML or PDF file. None: no reports.
    presets
        The optional presets plug-in, ``dash_cockpit.presets.plugin(store)``: a header
        button opens a dialog that saves the state (pinned) under a name, and lists,
        loads and deletes the store's presets. None: no presets.
    palette
        The optional command palette plug-in, ``dash_cockpit.palette.plugin()``:
        Ctrl+K, Cmd+K or a header button opens a searchable list of the pages, the
        page's tile settings, the shell's actions and the plug-ins' commands. None: no
        palette.
    page_links
        Where the page links are drawn: ``"header"``, badges beside the title, or
        ``"sidebar"``, none in the header: on a large window the sidebar's rail of
        page icons is the navigation, on a small one a column of links above the
        group controls.
    regions
        Groups placed by the app, group node id of the start state -> region
        (``shell.regions.REGIONS``): their controls show there on every page, in this
        order, even on a page that places none of their tiles, and their settings do
        not open. ``"left"``: the sidebar, above the page's own groups; ``"top"``: a
        band above the page's tiles; ``"bottom"``: a panel under the page, with a
        header icon that collapses it; ``"right"``: the aside, above the docked
        settings. A link that drops one names it there. None: none.
    collapsed
        The regions the app starts collapsed (``shell.regions.COLLAPSIBLE``):
        ``"left"`` the sidebar's panel folded, ``"bottom"`` the panel shut, ``"right"`` the
        aside a rail. The viewer's choice, kept in the browser, wins later (the
        sidebar and the bottom panel). None: none.

    Raises
    ------
    ValueError
        On an element kind that is not a name with a function, a ``max_width`` that
        is neither None nor a number of pixels, or pages that cannot be read or place
        a node the start state lacks (or a group), or a ``grid`` that names no app
        page, or a ``grid``, ``report``, ``presets`` or ``palette`` that is not a
        plug-in (``shell.plugins``), a ``page_links`` other than "header" or
        "sidebar", or ``regions`` that name a node the start state lacks, a tile, or
        an unknown region, or ``collapsed`` that is not a list of collapsible regions.
    """
    found, failures = load(backends)
    if start is None:
        initial = start_state(found.loaded())
    else:
        initial, notes = read_state(start)
        if initial is None:
            raise ValueError(f"start is not a state: {notes}")
    checked = options(
        initial,
        title=title,
        exporters=exporters,
        elements=elements,
        max_width=max_width,
        pages=pages,
        grid=grid,
        report=report,
        presets=presets,
        palette=palette,
        page_links=page_links,
        regions=regions,
        collapsed=collapsed,
    )
    # Mantine 9 (dash-mantine-components 3) runs on React 19
    _dash_renderer._set_react_version(REACT_VERSION)
    app = Dash(__name__, title=title, suppress_callback_exceptions=True)
    # the tile widths (``span``): column spans of the grid; the tiles' measured widths
    head = "".join(
        [
            style.STYLE,
            style.ICONS,
            clientside.WIDTH_SCRIPT,
            *(p.head() for p in checked.plugins),
        ]
    )
    app.index_string = app.index_string.replace("</head>", head + "</head>")
    app.layout = layout(checked, failures)
    cockpit = Cockpit(found, initial, checked)
    callbacks.register(app, cockpit)
    for plugin in checked.plugins:
        plugin.register(app, cockpit)
    return app
