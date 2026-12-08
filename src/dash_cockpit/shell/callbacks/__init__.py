"""The shell's callbacks, a fixed set registered at build; every one reads the state store ``ck-state``.

Four groups, each a module with its ``register_*``: ``routing`` (1 to 3), ``tiles`` (4),
``settings`` (5, follow, shown, 7) and ``actions`` (6, 8 and 9). They share the app's
``shell.context.Cockpit``; the JavaScript is in ``shell.clientside``.

1. hydrate: the link (``?s=``) or the start state into the store, once, on load;
2. page: the main area, navbar and page links, redrawn only when the page's nodes change;
3. router: each tile's ``resolved`` store (its values, its measured width,
   ``ck-width``, in steps, and the colour scheme ``ck-theme``: a switch re-runs every
   tile), updated only where its hash changed; scheme: the header's choice (light, dark,
   auto) kept in ``ck-scheme`` (local), the scheme in force into Mantine and
   ``ck-theme``, clientside; sidebar: the burger or the header's layout icon collapses or opens the navbar, kept in
   ``ck-sidebar`` (local), clientside;
4. tile (``MATCH``): a tile's body from ``run_node``, one request per changed tile, the
   groups' shared steps kept in one memo (``core.shared.Memo``) that the tiles share;
   refresh (``MATCH``): the menu's "Refresh" or a view's timer (``View.refresh``) runs
   the tile again (its group's shared step stays kept). Each runs on the state store
   and makes the answer's hash from it; of the client's ``resolved`` data only the
   width and the colour scheme are read;
5. sync: a control's change into the node it belongs to, then its ``on_event``
   (``"change"``);
6. menu item: an item of a view's own menu (``View.menu``) as an event of type
   ``"menu"``; events: a figure's click, selection or zoom (those its view asks for), an action
   button, a part of a project's element: the node's ``on_event``, its changes written
   into the nearest declaring node; a slider part that moves holds its tile (``ck-live``:
   the router skips it) until it is released; follow: after a change made
   elsewhere than in a control (``ck-rev``), the drawn controls take the stored values;
   shown: each control's box shown while its ``when`` holds, each section while one of
   its controls is;
7. settings: a node's controls in the drawer or docked beside the page (the AppShell's
   aside), as the viewer chose (``ck-place``, local; the header's control, clientside;
   a switch moves open settings); docked and closed, a rail whose gear opens them
   again; own: an "Own" switch copies or drops a key;
   layout: a group's choice of layout template into its node (the page redraws);
8. download: a tile's export, server-side; about: a tile's view and backend in the
   app's one dialog;
9. link: the pinned (or sparse) link into the clipboard; one too long is refused with a
   note;
The plug-ins (grid, report, presets) register their own callbacks.
"""

from dash import Dash

from dash_cockpit.shell.callbacks.actions import register_actions
from dash_cockpit.shell.callbacks.routing import register_routing
from dash_cockpit.shell.callbacks.settings import register_settings
from dash_cockpit.shell.callbacks.tiles import register_tiles
from dash_cockpit.shell.context import Cockpit

__all__ = [
    "register",
    "register_actions",
    "register_routing",
    "register_settings",
    "register_tiles",
]


def register(app: Dash, cockpit: Cockpit) -> None:
    """Register the shell's callbacks on an app whose layout is ``shell.app.layout`` of the cockpit's options.

    Parameters
    ----------
    app
        The Dash app.
    cockpit
        The app's context: backends, start state, options (pages, regions, grid,
        exporters, element kinds) and the memos of the groups' shared steps and of
        the tiles' elements.
    """
    register_routing(app, cockpit)
    register_tiles(app, cockpit)
    register_settings(app, cockpit)
    register_actions(app, cockpit)
