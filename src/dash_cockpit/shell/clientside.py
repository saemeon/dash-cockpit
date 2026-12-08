"""The shell's JavaScript: the script in the index page that measures the tiles' widths, and the clientside callbacks' functions, each with its constants filled in."""

from dash_cockpit.shell.nav import NAVBAR_BREAKPOINT, NAVBAR_RAIL, NAVBAR_WIDTH
from dash_cockpit.shell.panels import ASIDE_WIDTH, BOTTOM_HEIGHT
from dash_cockpit.shell.tile import WIDTH_DELAY, WIDTH_STEP

#: In the browser: each tile's inner width (``.ck-tile``, its id's ``node``), in steps of
#: ``WIDTH_STEP``, into the store ``ck-width`` (node -> pixels), only when a step changes;
#: a tile not laid out yet (width 0) is not measured. Installed once, before Dash; tiles
#: are found as they are added to the page. ``window.dashCockpitWidths()`` measures every
#: tile now and returns the widths (the callback ``measure`` after each page draw).
WIDTH_SCRIPT = """<script>
(function () {
  const STEP = WIDTH_STEP, DELAY = WIDTH_DELAY;
  const widths = {}, pending = new Map();
  let timer = null;
  function node(el) { try { return JSON.parse(el.id).node; } catch (e) { return null; } }
  function keep(id, px) {
    if (!(px > 0)) { return false; }
    const step = Math.round(px / STEP) * STEP;
    if (widths[id] === step) { return false; }
    widths[id] = step;
    return true;
  }
  function inner(el) {
    const cs = getComputedStyle(el);
    return el.clientWidth - parseFloat(cs.paddingLeft || 0) - parseFloat(cs.paddingRight || 0);
  }
  window.dashCockpitWidths = function () {
    document.querySelectorAll(".ck-tile").forEach(function (el) {
      const id = node(el);
      if (id !== null) { keep(id, inner(el)); }
    });
    return Object.assign({}, widths);
  };
  if (typeof ResizeObserver === "undefined") { return; }
  function flush() {
    timer = null;
    const dc = window.dash_clientside;
    if (!dc || !dc.set_props) { timer = setTimeout(flush, DELAY); return; }
    let changed = false;
    pending.forEach(function (px, id) { changed = keep(id, px) || changed; });
    pending.clear();
    if (changed) { dc.set_props("ck-width", {data: Object.assign({}, widths)}); }
  }
  const sizes = new ResizeObserver(function (entries) {
    let first = false;
    entries.forEach(function (e) {
      const id = node(e.target);
      if (id === null) { return; }
      first = first || !(id in widths);
      pending.set(id, e.contentRect.width);
    });
    clearTimeout(timer);
    if (first) { flush(); } else { timer = setTimeout(flush, DELAY); }
  });
  function each(root, f) {
    if (!(root instanceof Element)) { return; }
    if (root.classList.contains("ck-tile")) { f(root); }
    root.querySelectorAll(".ck-tile").forEach(f);
  }
  new MutationObserver(function (records) {
    records.forEach(function (r) {
      r.removedNodes.forEach(function (n) { each(n, function (el) { sizes.unobserve(el); }); });
      r.addedNodes.forEach(function (n) { each(n, function (el) { sizes.observe(el); }); });
    });
  }).observe(document.documentElement, {childList: true, subtree: true});
})();
</script>""".replace("WIDTH_STEP", str(WIDTH_STEP)).replace(
    "WIDTH_DELAY", str(WIDTH_DELAY)
)


#: In the browser: the triggered figure's ``relayoutData`` as ``{node, key, data, n}``,
#: unless it is empty or only ``autosize`` (a figure being drawn).
RELAYOUT = """
function () {
    const ctx = window.dash_clientside.callback_context;
    const moved = ctx.triggered.filter(t => t.value && Object.keys(t.value).some(k => k !== "autosize"));
    if (!moved.length) { return window.dash_clientside.no_update; }
    const t = moved[moved.length - 1];
    const id = JSON.parse(t.prop_id.slice(0, t.prop_id.lastIndexOf(".relayoutData")));
    return {node: id.node, key: id.key, data: t.value, n: Date.now()};
}
"""


#: In the browser: the colour scheme. The header's choice (light, dark, ``auto``: the
#: system's) is stored in ``ck-scheme`` (local); the stored choice draws the control on
#: load. The scheme in force goes to Mantine and ``ck-theme``.
SCHEME = """
function (picked, stored) {
    const trigger = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || "";
    const fromControl = trigger.startsWith("ck-scheme-choice");
    let choice = fromControl ? picked : stored;
    if (choice !== "light" && choice !== "dark") { choice = "auto"; }
    const system = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    const scheme = choice === "auto" ? system : choice;
    const nu = window.dash_clientside.no_update;
    return [fromControl ? choice : nu, fromControl ? nu : choice, scheme, scheme];
}
"""


#: In the browser: every tile's width, measured once a page is drawn (``ck-drawn``), so
#: a page's first run has its widths even when a message of the resize observer was
#: lost in the page's first callbacks. After a short wait for the page to be laid out.
MEASURE = """
function (drawn) {
    const nu = window.dash_clientside.no_update;
    return new Promise(function (done) {
        setTimeout(function () {
            const found = window.dashCockpitWidths ? window.dashCockpitWidths() : {};
            done(Object.keys(found).length ? found : nu);
        }, __DELAY__);
    });
}
""".replace("__DELAY__", str(WIDTH_DELAY))


#: In the browser: where a tile's settings open. The header's choice (drawer, docked)
#: is stored in ``ck-place`` (local); the stored choice draws the control on load.
PLACE = """
function (picked, stored) {
    const trigger = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || "";
    const fromControl = trigger.startsWith("ck-place-choice");
    let choice = fromControl ? picked : stored;
    if (choice !== "docked") { choice = "drawer"; }
    const nu = window.dash_clientside.no_update;
    return [fromControl ? choice : nu, fromControl ? nu : choice];
}
"""


#: In the browser: the sidebar. The burger (small windows) and the layout icon (large
#: windows, ``ck-toggle-left``) are stored in ``ck-sidebar`` (local:
#: ``{"mobile": open, "desktop": open}``); the stored state draws the burger and the
#: AppShell's navbar on load. On a large window the navbar is the rail of page icons
#: (``NAVBAR_RAIL``) with the panel beside it while open; on a small one, closed is
#: hidden. A page whose panel is drawn empty (``ck-navbar``: no group controls) has the
#: rail alone and no layout icon, whatever is stored; a panel not drawn yet counts as
#: filled, so the first draw does not jump. ``__DESKTOP__`` is filled at registration:
#: open on a large window until the viewer chose (``build(collapsed=)``).
SIDEBAR = (
    """
function (mobile, clicks, stored, panel) {
    const trigger = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || "";
    const fromBurger = trigger.startsWith("ck-burger-mobile");
    const fromIcon = trigger.startsWith("ck-toggle-left") && clicks;
    let open = Object.assign({mobile: false, desktop: __DESKTOP__}, stored || {});
    if (fromBurger) { open.mobile = !!mobile; }
    if (fromIcon) { open.desktop = !open.desktop; }
    const empty = Array.isArray(panel) && !panel.length;
    const navbar = {width: open.desktop && !empty ? __FULL__ : __RAIL__, breakpoint: "__BREAKPOINT__", collapsed: {mobile: !open.mobile, desktop: false}};
    const nu = window.dash_clientside.no_update;
    return [fromBurger || fromIcon ? open : nu, open.mobile, navbar, empty ? {display: "none"} : {}];
}
""".replace("__FULL__", str(NAVBAR_WIDTH))
    .replace("__RAIL__", str(NAVBAR_RAIL))
    .replace("__BREAKPOINT__", NAVBAR_BREAKPOINT)
)


#: In the browser: a click on the current page's icon in the rail folds or unfolds the
#: sidebar's panel: it flips ``desktop`` in ``ck-sidebar``, and ``SIDEBAR`` draws the
#: navbar. A newly drawn icon (no click yet) and a page with an empty panel change
#: nothing. ``__DESKTOP__`` as in ``SIDEBAR``.
RAIL = """
function (clicks, stored, panel) {
    const nu = window.dash_clientside.no_update;
    const trigger = (window.dash_clientside.callback_context.triggered[0] || {}).value;
    if (!trigger || (Array.isArray(panel) && !panel.length)) { return nu; }
    const open = Object.assign({mobile: false, desktop: __DESKTOP__}, stored || {});
    open.desktop = !open.desktop;
    return open;
}
"""


#: In the browser: the header's layout icons filled (``ck-on``) while their side is
#: open: the sidebar's panel beside its rail; the settings in the drawer, or docked, not a
#: rail, their panel shown (the aside may hold only the right region's groups).
LAYOUT_ICONS = """
function (navbar, aside, drawer, panel) {
    const left = (navbar || {}).width === __FULL__;
    const docked = aside || {};
    const shown = (panel || {}).display !== "none";
    const right = !!drawer || (!(docked.collapsed || {}).desktop && docked.width === __ASIDE__ && shown);
    return ["ck-ico ck-ico-left" + (left ? " ck-on" : ""), "ck-ico ck-ico-right" + (right ? " ck-on" : "")];
}
""".replace("__FULL__", str(NAVBAR_WIDTH)).replace("__ASIDE__", str(ASIDE_WIDTH))


#: In the browser: the bottom panel (``build(regions={id: "bottom"})``). The header's
#: icon ``ck-toggle-bottom`` opens or shuts it; the state is stored in ``ck-panel``
#: (local), which draws the AppShell's footer and the icon (``ck-on``: open) on load.
#: ``__OPEN__`` is filled at registration: open until the viewer chose
#: (``build(collapsed=)``).
BOTTOM = """
function (clicks, stored) {
    const trigger = (window.dash_clientside.callback_context.triggered[0] || {}).prop_id || "";
    const fromIcon = trigger.startsWith("ck-toggle-bottom") && clicks;
    let open = __OPEN__;
    if (stored === true || stored === false) { open = stored; }
    if (fromIcon) { open = !open; }
    const nu = window.dash_clientside.no_update;
    return [fromIcon ? open : nu, {height: __HEIGHT__, collapsed: !open}, "ck-ico ck-ico-bottom" + (open ? " ck-on" : "")];
}
""".replace("__HEIGHT__", str(BOTTOM_HEIGHT))


#: In the browser: a tile's answer (``result``: ``{hash, body}``) into its body, only while
#: its hash is the tile's current ``resolved`` hash; an answer for older values (a slow
#: run, a refresh begun before a change) is dropped (BP §6.4).
SHOW = """
function (result, resolved) {
    const nu = window.dash_clientside.no_update;
    if (!result) { return nu; }
    const now = resolved ? resolved.hash : null;
    const ran = result.hash === undefined ? null : result.hash;
    return ran === (now === undefined ? null : now) ? result.body : nu;
}
"""


#: In the browser: a page change frees a held slider (``ck-live``), so the router runs
#: its tile again.
FREE = """
function (pathname) {
    return null;
}
"""


#: In the browser: a landing (``ck-landing``: ``{page, focus, n}``) goes to its page and
#: scrolls its tile into view under the header, again while the page draws (for a few
#: seconds after the path changes).
LANDING = """
function (landing) {
    const nu = window.dash_clientside.no_update;
    if (!landing) { return nu; }
    const focus = landing.focus;
    if (focus) {
        let tries = 0;
        const go = () => {
            const el = Array.from(document.querySelectorAll("[id^='{']")).find((e) => {
                try {
                    const id = JSON.parse(e.id);
                    return id.role === "tile" && id.node === focus;
                } catch (err) { return false; }
            });
            // the page and its tiles draw after the path changes and may move the
            // tile again: scroll until it stays under the header, for a few seconds
            if (el && Math.abs(el.getBoundingClientRect().top - 72) > 24) {
                el.style.scrollMarginTop = "72px";
                el.scrollIntoView({block: "start"});
            }
            if (tries++ < 24) { setTimeout(go, 250); }
        };
        setTimeout(go, 200);
    }
    return landing.page ? landing.page : nu;
}
"""
