"""The navigation: the AppShell's navbar, the page links (header badges or sidebar links) and the sidebar's rail of page icons."""

from collections.abc import Mapping
from typing import Any

import dash_mantine_components as dmc
from dash import ALL, dcc

#: The width in pixels of the sidebar's rail of page icons: on a large window it always
#: shows, and the sidebar folded is the rail alone.
NAVBAR_RAIL = 56

#: The width in pixels of the sidebar's panel (the group controls) beside the rail.
NAVBAR_PANEL = 280

#: The sidebar's width in pixels on a large window, its panel open, and the window
#: width below which it overlays the page (Mantine's breakpoint; ``shell.app.navbar``).
NAVBAR_WIDTH = NAVBAR_RAIL + NAVBAR_PANEL

NAVBAR_BREAKPOINT = "sm"

#: The ``type`` of the id of the current page's icon in the rail (``rail_id``).
RAIL_TYPE = "ck-rail"

#: The id pattern of the current page's icon in the rail, whichever page it is.
RAIL_CURRENT = {"type": RAIL_TYPE, "page": ALL}


def rail_id(page_id: str) -> dict:
    """Return the id of a page's icon in the rail while it is the current page."""
    return {"type": RAIL_TYPE, "page": page_id}


def navbar(*, mobile: bool = False, desktop: bool = True) -> dmc.AppShell.Navbar:
    """Return the AppShell's ``navbar``: open or hidden on small windows (``mobile``); on large ones the rail of page icons, with the panel beside it (``desktop``) or alone."""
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


def initials(label: str) -> str:
    """Return a page's icon in the sidebar's rail: the first letters of its first two words, or of one word its first two letters ("Board" and "Baseline" stay apart)."""
    words = [w for w in label.split() if w[:1].isalnum()]
    if len(words) == 1:
        return words[0][:2].title()
    return "".join(w[0] for w in words[:2]).upper() or "·"


def rail(
    items: list[tuple[str, str]],
    current: str | None,
    icons: Mapping[str, str] | None = None,
) -> list:
    """Return the sidebar's rail (large windows): an icon per page (``(id, label)``; ``icons``: a page's own, by id, else its initials), its name on hover. Another page's icon is a link to it; the current page's is marked and is a button (``rail_id``: it folds and unfolds the panel)."""
    icons = icons or {}
    found = []
    for page_id, label in items:
        here = page_id == current
        # the current page's icon is a button with an id: its click folds the panel
        own: dict[str, Any] = {"id": rail_id(page_id), "n_clicks": 0} if here else {}
        button = dmc.ActionIcon(
            icons.get(page_id) or initials(label),
            variant="filled" if here else "subtle",
            color=None if here else "gray",
            size="lg",
            **own,
            **{"aria-label": label},
        )
        icon = dmc.Tooltip(button, label=label, position="right")
        found.append(
            icon if here else dcc.Link(icon, href="/" + page_id, refresh=False)
        )
    return found
