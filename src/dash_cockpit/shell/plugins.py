"""The plug-in protocol: what ``build`` takes as ``grid=``, ``report=`` and ``presets=``.

A plug-in is an object with four methods; the shell calls each once, at build:
``head()`` (HTML put into the index page's head: CSS, scripts), ``header()`` (the
header's components), ``dialogs()`` (components at the layout's root) and
``register(app, cockpit)`` (its callbacks; ``cockpit`` is the shell's
``shell.context.Cockpit``). The layout grid is also asked to draw its pages
(``GridPlugin``). Plug-ins are named one per keyword, never in a generic list, and the
shell imports none of them.
"""

from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Protocol

from dash import Dash

from dash_cockpit.core.backend import Backend
from dash_cockpit.core.state import State

if TYPE_CHECKING:
    from dash_cockpit.shell.context import Cockpit

#: The methods every plug-in has.
METHODS = ("head", "header", "dialogs", "register")


class Plugin(Protocol):
    """A plug-in of the shell (``dash_cockpit.presets.plugin``, ``dash_cockpit.report.plugin``)."""

    def head(self) -> str:
        """Return the HTML put into the index page's head."""
        ...

    def header(self) -> list:
        """Return the header's components."""
        ...

    def dialogs(self) -> list:
        """Return the components at the layout's root."""
        ...

    def register(self, app: Dash, cockpit: "Cockpit") -> None:
        """Register the callbacks."""
        ...


class GridPlugin(Plugin, Protocol):
    """The layout grid (``dash_cockpit.grid.plugin``): a plug-in that draws the tiles of its pages."""

    #: The pages it draws: app page ids, or without app pages top-level group node ids.
    pages: frozenset[str]
    #: The note on its pages when it cannot draw them (they are drawn as usual).
    unavailable: str

    def draw(
        self,
        state: State,
        node_ids: Sequence[str],
        backends: Mapping[str, Backend],
        *,
        tile: Callable,
        template: Sequence[Sequence[str]] | None = None,
        areas: Mapping[str, str] | None = None,
    ) -> list | None:
        """Return a page's tiles in the grid; None when it is not available."""
        ...


def check(name: str, plugin: object, *, extra: Sequence[str] = ()) -> None:
    """Raise ``ValueError`` when ``plugin`` lacks a method of ``METHODS`` or an attribute of ``extra``; ``name`` is its keyword of ``build``."""
    lacking = [a for a in METHODS if not callable(getattr(plugin, a, None))]
    lacking += [a for a in extra if not hasattr(plugin, a)]
    if lacking:
        raise ValueError(
            f"{name} is a plug-in (dash_cockpit.{name}.plugin(...)), not {plugin!r}: "
            f"it lacks {', '.join(lacking)}"
        )
