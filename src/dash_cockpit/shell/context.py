"""The context the shell's callbacks and the plug-ins share: the backends, the start state, the options, the memo of shared steps, and the pages."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.pages import page_of, placed
from dash_cockpit.core.shared import Memo
from dash_cockpit.core.state import State, index
from dash_cockpit.core.state import page_of as page_of_group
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
        A tile's elements by node, ``resolved`` hash and request: a tile on two pages,
        or back on one, is drawn without running again.
    """

    backends: Mapping[str, Backend]
    start: State
    options: Options
    memo: Memo = field(default_factory=Memo)
    results: Memo = field(default_factory=lambda: Memo(64))

    def page(self, state: State, pathname: str | None) -> str | None:
        """Return the id of the page a path shows: an app page's, else a top-level group's."""
        if self.options.pages:
            shown = page_of(self.options.pages, pathname)
            return shown.id if shown is not None else None
        return page_of_group(state, pathname)

    def page_tiles(self, state: State, page: str | None) -> list[str] | None:
        """Return an app page's tiles in the order of its areas; None without app pages."""
        found = next((p for p in self.options.pages if p.id == page), None)
        return [n for n, _ in placed(found, state)] if found is not None else None

    def page_title(self, state: State, page: str | None) -> str:
        """Return a page's title: an app page's label, else a top-level group's title ("" for no page)."""
        found = next((p for p in self.options.pages if p.id == page), None)
        if found is not None:
            return found.label
        node = index(state).get(page) if page else None
        return self.title(node) if node else ""

    def title(self, node: Mapping) -> str:
        """Return a node's title (``shell.tile.title``)."""
        return tile.title(node, self.backends)
