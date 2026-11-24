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

import dash_mantine_components as dmc
from dash import Dash, html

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


def header_button(
    label: str,
    icon: str,
    *,
    id: str,
    variant: str = "light",
    kbd: str | None = None,
    title: str | None = None,
) -> dmc.Button:
    """Return a plug-in's header button: an icon and a label; on a narrow header the icon alone, with the label as its tooltip and name.

    Parameters
    ----------
    label
        The button's text; also its ``aria-label``.
    icon
        The name of its icon in ``shell.style.ICONS`` (``report``, ``presets``,
        ``commands``).
    id
        The button's id.
    variant
        The Mantine variant of the button.
    kbd
        A keyboard shortcut shown after the label, hidden with it.
    title
        The tooltip; None: the label.
    """
    # the label (and the key) in spans the CSS hides on a narrow header
    # (``style.HEADER_COMPACT``); the tooltip on the whole content, so it shows on the icon
    parts: list = [
        html.Span(className=f"ck-ico ck-ico-{icon}"),
        html.Span(label, className="ck-label"),
    ]
    if kbd is not None:
        parts.append(html.Span(dmc.Kbd(kbd, size="xs"), className="ck-label"))
    button = dmc.Button(
        html.Span(parts, title=title or label, className="ck-hbtn-inner"),
        id=id,
        n_clicks=0,
        variant=variant,
        size="xs",
        className="ck-hbtn",
        **{"aria-label": label},
    )
    return button


def check(name: str, plugin: object, *, extra: Sequence[str] = ()) -> None:
    """Raise ``ValueError`` when ``plugin`` lacks a method of ``METHODS`` or an attribute of ``extra``; ``name`` is its keyword of ``build``."""
    lacking = [a for a in METHODS if not callable(getattr(plugin, a, None))]
    lacking += [a for a in extra if not hasattr(plugin, a)]
    if lacking:
        raise ValueError(
            f"{name} is a plug-in (dash_cockpit.{name}.plugin(...)), not {plugin!r}: "
            f"it lacks {', '.join(lacking)}"
        )
