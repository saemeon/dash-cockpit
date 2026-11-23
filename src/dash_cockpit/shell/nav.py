"""The navigation: the AppShell's navbar, the page links (header badges or sidebar links), the sidebar's rail of page icons, and the groups shown in the sidebar on every page."""

from collections.abc import Mapping

import dash_mantine_components as dmc
from dash import dcc

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.state import (
    State,
    pages,
)
from dash_cockpit.shell.tile import title

#: The sidebar's width in pixels and the window width below which it overlays the page
#: (Mantine's breakpoint; ``shell.app.navbar``).
NAVBAR_WIDTH = 280

NAVBAR_BREAKPOINT = "sm"

#: The width in pixels of the sidebar collapsed on a large window: a rail of page icons.
NAVBAR_RAIL = 56


def navbar(*, mobile: bool = False, desktop: bool = True) -> dmc.AppShell.Navbar:
    """Return the AppShell's ``navbar``: open or hidden on small windows (``mobile``), open or a rail of page icons on large ones (``desktop``)."""
    return {
        "width": NAVBAR_WIDTH if desktop else NAVBAR_RAIL,
        "breakpoint": NAVBAR_BREAKPOINT,
        "collapsed": {"mobile": not mobile, "desktop": False},
    }


def links(
    items: list[tuple[str, str]], current: str | None, *, sidebar: bool = False
) -> list:
    """Return a link to every page (``(id, label)``), the current one marked: badges in a row for the header, or a column of links for the sidebar."""
    if sidebar:
        found = [
            dmc.NavLink(
                label=label,
                href="/" + page_id,
                active=page_id == current,
                refresh=False,
                variant="light",
            )
            for page_id, label in items
        ]
        return [*found, dmc.Divider(my="sm")] if found else []
    return [
        dcc.Link(
            dmc.Badge(
                label,
                variant="filled" if page_id == current else "light",
                style={"cursor": "pointer"},
            ),
            href="/" + page_id,
            refresh=False,
        )
        for page_id, label in items
    ]


def stacked(*parts: list) -> list:
    """Return parts of the navbar one under the other, a divider between two that are not empty."""
    found: list = []
    for part in parts:
        if part:
            found += [dmc.Divider(my="sm"), *part] if found else list(part)
    return found


def page_items(state: State, backends: Mapping[str, Backend]) -> list[tuple[str, str]]:
    """Return ``(id, label)`` of every page without app pages: the top-level groups."""
    return [(node["id"], title(node, backends)) for node in pages(state)]


def nav(
    state: State,
    page: str | None,
    backends: Mapping[str, Backend],
    *,
    sidebar: bool = False,
) -> list:
    """Return a link to every page (the top-level groups), the current one marked (``links``)."""
    return links(page_items(state, backends), page, sidebar=sidebar)


def initials(label: str) -> str:
    """Return a page's icon in the sidebar's rail: the first letters of its first two words, or of one word its first two letters ("Board" and "Baseline" stay apart)."""
    words = [w for w in label.split() if w[:1].isalnum()]
    if len(words) == 1:
        return words[0][:2].title()
    return "".join(w[0] for w in words[:2]).upper() or "·"


def rail(items: list[tuple[str, str]], current: str | None) -> list:
    """Return the sidebar's rail (the sidebar collapsed on a large window): an icon per page (``(id, label)``), its name on hover, the current one marked."""
    return [
        dcc.Link(
            dmc.Tooltip(
                dmc.ActionIcon(
                    initials(label),
                    variant="filled" if page_id == current else "subtle",
                    color="gray" if page_id != current else None,
                    size="lg",
                    **{"aria-label": label},
                ),
                label=label,
                position="right",
            ),
            href="/" + page_id,
            refresh=False,
        )
        for page_id, label in items
    ]
