"""The shell's CSS, put into the index page's head at build."""

from urllib.parse import quote

from dash_cockpit.shell.nav import NAVBAR_RAIL
from dash_cockpit.shell.page import TEMPLATE_BREAKPOINT

#: The width of the header's actions below which a plug-in's header button shows its
#: icon alone (``plugins.header_button``).
HEADER_COMPACT = "1000px"

#: The tile width below which a ``columns`` element stands in one column.
COLUMNS_MIN = "480px"

#: The CSS of tile widths: a tile of span 2 takes two columns where the grid has two or
#: more (one column: the whole row), a tile of span "full" the whole row. A layout
#: template: its areas (``--ck-areas``) and columns (``--ck-columns``) from the
#: breakpoint on, each tile in its area (``--ck-area``); below, one column. A frameless
#: tile's menu; the top band and the bottom panel (groups side by side, their controls
#: in a row); a ``columns`` element in one column in a tile narrower than
#: ``COLUMNS_MIN``; nested bands and the kit's Dash core components (their ``--Dash-*``
#: variables) in the dark scheme.
STYLE = (
    """<style>
.ck-span-full { grid-column: 1 / -1; }
@media (min-width: 62em) { .ck-span-2 { grid-column: span 2; } }
.ck-template { display: grid; gap: var(--mantine-spacing-md); grid-template-columns: minmax(0, 1fr); }
@media (min-width: BREAKPOINT) {
  .ck-template { grid-template-areas: var(--ck-areas); grid-template-columns: var(--ck-columns); }
  .ck-template > .ck-area { grid-area: var(--ck-area); }
}
.ck-template + .ck-grid { margin-top: var(--mantine-spacing-md); }
.ck-bare { position: relative; }
.ck-bare > .ck-menu { position: absolute; top: 0; right: 0; z-index: 2; opacity: 0; transition: opacity 0.15s; }
.ck-bare:hover > .ck-menu, .ck-bare:focus-within > .ck-menu { opacity: 1; }
@media (hover: none) { .ck-bare > .ck-menu { opacity: 0.6; } }
.ck-tile { container-type: inline-size; }
.ck-navbar-shell, .ck-aside-shell { container-type: inline-size; }
.ck-nav-rail { flex: 0 0 NAVBAR_RAILpx; max-width: 100%; display: flex; flex-direction: column; align-items: center; gap: 6px; padding-top: 10px; overflow-y: auto; border-right: 1px solid var(--app-shell-border-color); }
.ck-nav-panel { flex: 1; min-width: 0; overflow-y: auto; padding: var(--mantine-spacing-md); }
@container (max-width: 120px) {
  .ck-wide { display: none; }
  .ck-nav-rail { border-right: 0; }
}
.ck-region-top { padding: var(--mantine-spacing-sm) var(--mantine-spacing-md); margin-bottom: var(--mantine-spacing-md); border-radius: var(--mantine-radius-sm); }
.ck-region-bottom { padding: var(--mantine-spacing-sm) var(--mantine-spacing-md); }
.ck-region-row { display: flex; flex-wrap: wrap; gap: var(--mantine-spacing-xl); align-items: flex-start; }
.ck-region-group { display: flex; flex-wrap: wrap; gap: 0 var(--mantine-spacing-md); align-items: flex-end; min-width: 0; }
.ck-region-group > * { flex: 0 1 200px; }
.ck-region-group > :first-child, .ck-region-group > .mantine-Accordion-root { flex-basis: 100%; }
.ck-band { background: var(--mantine-color-gray-0); }
[data-mantine-color-scheme="dark"] .ck-band { background: var(--mantine-color-dark-6); }
[data-mantine-color-scheme="dark"] .ck-control > button { background: var(--mantine-color-default); color: var(--mantine-color-text); border: 1px solid var(--mantine-color-default-border); border-radius: 4px; }
:root[data-mantine-color-scheme="dark"] {
  --Dash-Fill-Inverse-Strong: var(--mantine-color-body);
  --Dash-Text-Primary: var(--mantine-color-text);
  --Dash-Text-Strong: var(--mantine-color-text);
  --Dash-Text-Weak: var(--mantine-color-dimmed);
  --Dash-Text-Disabled: var(--mantine-color-dark-3);
  --Dash-Stroke-Strong: var(--mantine-color-dark-3);
  --Dash-Stroke-Weak: var(--mantine-color-dark-4);
  --Dash-Fill-Interactive-Weak: rgba(255, 255, 255, 0.05);
  --Dash-Fill-Primary-Hover: rgba(255, 255, 255, 0.06);
  --Dash-Fill-Primary-Active: rgba(255, 255, 255, 0.1);
  --Dash-Fill-Disabled: rgba(255, 255, 255, 0.08);
  --Dash-Shading-Strong: rgba(0, 0, 0, 0.6);
  --Dash-Shading-Weak: rgba(0, 0, 0, 0.4);
}
.ck-header-actions { container-type: inline-size; flex: 1 1 0; }
.ck-header-actions > * { flex-shrink: 0; }
.ck-header-actions > :first-child { margin-left: auto; }
.ck-hbtn-inner { display: inline-flex; align-items: center; gap: 6px; }
@container (max-width: HEADER_COMPACT) { .ck-hbtn .ck-label { display: none; } }
@container (max-width: COLUMNS_MIN) { .ck-columns { grid-template-columns: minmax(0, 1fr) !important; } }
</style>""".replace("NAVBAR_RAIL", str(NAVBAR_RAIL))
    .replace("BREAKPOINT", TEMPLATE_BREAKPOINT)
    .replace("COLUMNS_MIN", COLUMNS_MIN)
    .replace("HEADER_COMPACT", HEADER_COMPACT)
)


def _icon(divider: int, fill: int | None, *, across: bool = False) -> str:
    """Return a 16 px layout icon as a CSS ``url()``: a window with a side divided off at ``divider``, that side filled from ``fill`` when open; ``across``: the bottom divided off, not a side."""
    frame = "<rect x='1.5' y='2.5' width='13' height='11' rx='1.5' fill='none' stroke='black'/>"
    line = (
        f"<path d='M1.5 {divider}.5h13' stroke='black'/>"
        if across
        else f"<path d='M{divider}.5 2.5v11' stroke='black'/>"
    )
    if fill is None:
        side = ""
    elif across:
        side = f"<rect x='2' y='{fill}' width='12' height='3' fill='black'/>"
    else:
        side = f"<rect x='{fill}' y='3' width='4' height='10' fill='black'/>"
    svg = f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'>{frame}{line}{side}</svg>"
    return f'url("data:image/svg+xml,{quote(svg)}")'


def _svg(body: str) -> str:
    """Return a 16 px line icon of SVG parts (stroked in black, 1 px) as a CSS ``url()``."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none'"
        f" stroke='black'>{body}</svg>"
    )
    return f'url("data:image/svg+xml,{quote(svg)}")'


def _slider(y: float, knob: float) -> str:
    """Return one row of the settings icon: a line broken by a ring at ``knob``."""
    return (
        f"<path d='M1.5 {y}H{knob - 2}M{knob + 2} {y}H14.5'/>"
        f"<circle cx='{knob}' cy='{y}' r='1.75'/>"
    )


#: The settings icon: three sliders.
SETTINGS = _svg(_slider(3.5, 10.5) + _slider(8, 5.5) + _slider(12.5, 9.5))
#: The info icon: an "i" in a circle.
INFO = _svg(
    "<circle cx='8' cy='8' r='6.5'/><path d='M8 7v4.5'/>"
    "<circle cx='8' cy='4.75' r='0.5' fill='black'/>"
)

#: The header buttons' icons: a page with lines (report), a bookmark (presets), a
#: prompt (commands).
REPORT = _svg(
    "<path d='M3.5 1.5h6l3 3v10h-9z'/><path d='M9.5 1.5v3h3M5.5 8h5M5.5 10.5h5'/>"
)
PRESETS = _svg("<path d='M4 1.5h8v13l-4-3-4 3z'/>")
COMMANDS = _svg(
    "<rect x='1.5' y='2.5' width='13' height='11' rx='1.5'/><path d='M4.5 6l2 2-2 2M8 10.5h3.5'/>"
)

#: The CSS of the header's layout icons (like VS Code's) and the settings and info
#: icons: a mask in the text colour, so they follow the colour scheme; ``ck-on`` fills
#: the side (or the bottom) that is open.
ICONS = f"""<style>
.ck-ico {{ display: inline-block; width: 16px; height: 16px; background: currentColor; -webkit-mask: var(--ck-ico) center / contain no-repeat; mask: var(--ck-ico) center / contain no-repeat; }}
.ck-ico-left {{ --ck-ico: {_icon(5, None)}; }}
.ck-ico-left.ck-on {{ --ck-ico: {_icon(5, 2)}; }}
.ck-ico-bottom {{ --ck-ico: {_icon(9, None, across=True)}; }}
.ck-ico-bottom.ck-on {{ --ck-ico: {_icon(9, 10, across=True)}; }}
.ck-ico-right {{ --ck-ico: {_icon(10, None)}; }}
.ck-ico-right.ck-on {{ --ck-ico: {_icon(10, 10)}; }}
.ck-ico-settings {{ --ck-ico: {SETTINGS}; }}
.ck-ico-info {{ --ck-ico: {INFO}; }}
.ck-ico-report {{ --ck-ico: {REPORT}; }}
.ck-ico-presets {{ --ck-ico: {PRESETS}; }}
.ck-ico-commands {{ --ck-ico: {COMMANDS}; }}
</style>"""
