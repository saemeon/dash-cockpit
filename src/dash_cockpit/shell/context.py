"""The context the shell's callbacks and the plug-ins share: the backends, the start state, the options, the memo of shared steps, and the pages."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.pages import Page, page_by_path, placed
from dash_cockpit.core.shared import Memo
from dash_cockpit.core.state import State, index, is_group, on_page
from dash_cockpit.core.state import pages as state_pages
from dash_cockpit.shell import tile
from dash_cockpit.shell.options import Options


@dataclass(frozen=True)
class Cockpit:
    """One app's context, made at build; read only.

    Parameters
    ----------
    backends
        The backends, by id.
    start
        The state the app starts with when the link holds none.
    options
        The app's options (``shell.options.options``).
    memo
        Where the groups' shared steps are kept, for the tiles and downloads.
    results
        A tile's elements by node, the hash of the state it ran on (made by the server)
        and the request's user and language: a tile on two pages,
        or back on one, is drawn without running again.
    """

    backends: Mapping[str, Backend]
    start: State
    options: Options
    memo: Memo = field(default_factory=Memo)
    results: Memo = field(default_factory=lambda: Memo(64))

    def pages(self, state: State) -> tuple[Page, ...]:
        """Return the app's pages: its app pages, else a page per top-level group of the state (``Page.group``), labelled with the group's title.

        The group pages are made from the state in force, so a link or preset with
        other top-level groups shows those.
        """
        if self.options.pages:
            return self.options.pages
        found = tuple(
            Page(id=n["id"], label=self.title(n), template=(), group=n["id"])
            for n in state_pages(state)
        )
        return found

    def page(self, state: State, pathname: str | None) -> Page | None:
        """Return the page a path shows: ``/<page id>``, else the first (None: no page, as a state without groups)."""
        return page_by_path(self.pages(state), pathname)

    def page_tiles(self, state: State, page: Page | None) -> list[str]:
        """Return a page's tiles in reading order: an app page's in the order of its areas, a group page's as drawn (with the loose tiles on the first); no page: every tile."""
        nodes = index(state)
        if page is None:
            return [n["id"] for n in state["nodes"] if not is_group(n)]
        if page.group is None:
            return [n for n, _ in placed(page, state)]
        return [i for i in on_page(state, page.group) if not is_group(nodes[i])]

    def title(self, node: Mapping) -> str:
        """Return a node's title (``shell.tile.title``)."""
        return tile.title(node, self.backends)
