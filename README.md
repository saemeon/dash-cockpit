[![PyPI](https://img.shields.io/pypi/v/dash-cockpit)](https://pypi.org/project/dash-cockpit/)
[![Python](https://img.shields.io/pypi/pyversions/dash-cockpit)](https://pypi.org/project/dash-cockpit/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Dash](https://img.shields.io/badge/Dash-008DE4?logo=plotly&logoColor=white)](https://dash.plotly.com/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![ty](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json)](https://github.com/astral-sh/ty)
[![prek](https://img.shields.io/badge/prek-checked-blue)](https://github.com/saemeon/prek)

# dash-cockpit

A cockpit for compute backends, on Plotly Dash. A project plugs in a **backend**: views
(functions from values to elements: figures, tables, text) and groups (shared controls),
with every setting described as data. The cockpit draws the controls, places the tiles,
keeps the state in one store and writes it into a link that reproduces the view.

## Install

`pip install dash-cockpit` (Python 3.10 or later; Dash 4, dash-mantine-components 3).
The extras: `dash-cockpit[grid]` for pages whose tiles are moved and resized, and
`dash-cockpit[report]` for reports. The report extra needs dash-reportbuilder, which is
not on PyPI yet: install it from its repository first.

## Concepts

| Term | Meaning |
|---|---|
| backend | views and groups; a `Backend` or a plain mapping with the same keys (it imports nothing of dash-cockpit) |
| control | one settable value as data (`Control`: select, multiselect, radio, checklist, switch, slider, range, number, action, json, ref); its `section` names the collapsible section it is drawn in; a slider's or range's `updatemode`: `"mouseup"` (default, sent on release) or `"drag"` (sent while it moves, the tiles follow the hand); `hidden=True`: never drawn (not in the navbar or drawer, not offered as "Own"), but held, coerced, written by events and kept in links and presets; `help`: plain text for readers, an (i) beside its label (below) |
| view | `run(values, context) -> list[Element]`, with the tile's own controls (`context`: `node`, `span` in force, `width_px` and `theme` below, `shared` with a group's `prepare`, `reference` (None or the group compared with), and in the app `user`, `locale`, `request_id` when known); optional `description`, `link`, `menu` (the tile menu, below), `on_event`, `export`, `ownable` (the group keys a tile may own; default all), `span` (the tile's width: `1`, `2` or `"full"`, the whole row; default 1), `area` (its area in a layout template; default the view's key), `height` (`"auto"`: at least 280 px, a frameless tile its content's; `"tall"`: at least 560 px; or pixels, 80 to 4000, fixed and scrolled), `chrome` (False: no frame or title bar, the `⋯` menu in the top right corner, shown on hover or focus, faintly on touch screens), `refresh` (seconds between automatic re-runs, below) |
| group | shared controls; a tile inherits from the groups it sits in, nearest first; optional `prepare(values, context) -> result`: a shared step (below) |
| node | one entry of the state: a tile (a view) or a group, with its own values and an optional `parent`; a tile's `span` and `area` override its view's, a group's `layout` names its template (all kept in links) |
| element | `{"kind": "figure" \| "table" \| "text" \| "note", "data": ...}`; optional `title`, `caption`, `table`, `export_kind`, `info` (plain text for readers, below); containers `columns` and `stack` hold other elements (below) |
| link | `?s=<token>`: the state, pinned (every value, the group defaults a tile reads outside any group, and the backend version; a tile written under another version shows a note) or sparse ("follow the defaults"); the token compressed (`z.` prefix) when that is shorter; a link over 16,000 characters is refused with a note, never shortened |

Nothing is shared unless a tile sits in a group. A tile may set an inherited key itself ("Own").

A view's `context["width_px"]` is its tile's inner width in pixels as the browser last
measured it, rounded to 50 px (`shell.tile.WIDTH_STEP`); None before the first measure
and in downloads, reports and headless runs. A tile re-runs when its width crosses a step
(a resize settles for 150 ms first), never on every pixel; every tile is measured
again once a page is drawn, so the first values arrive without a resize. The widths are UI state
(the store `ck-width`): not in links, presets or recipes.

## The request's context

In the app, a view's context also carries what is known of the request (headless runs
and reports get none of these keys; a key not known is absent, so read with `.get`):

- `user`: `flask.g.cockpit_user`, set by the deployment's auth middleware (a
  `before_request` hook on `app.server`);
- `locale`: the best language of the `Accept-Language` header (`"de-CH"`);
- `request_id`: the `X-Request-ID` header, else `flask.g.cockpit_request_id`.

Downloads get them too; the groups' shared steps do not (they are kept by values, for
every viewer). Headless: `run_node(..., deployment={"locale": "fr"})`.

## Tile menu

Every tile's settings button (a flat sliders icon, beside its (i) and its `⋯` menu)
opens its settings. Its `⋯` menu offers Settings (the same), its view's own items, then
Refresh, Download and About. The header's layout icons, the settings icon and the (i)
are line icons drawn as CSS masks in the text colour (`shell.style.ICONS`), so they
follow light and dark.

- `View.menu`: items `{"id": ..., "label": ..., "href": ...}` (or `MenuItem`; `id`
  matches `ID`, `href` optional). An item with `href` opens the link in a new tab; one
  without reaches the view's `on_event` as `{"type": "menu", "source": <id>, "data":
  None}`, its changes written as any event's.

- **Refresh** runs that tile again at its values in force (its body only; nothing else
  is redrawn). The groups' shared steps are pure and stay kept (the memo is keyed by
  their values), so a refresh does not prepare again: a view whose data changes while
  the page is open loads it in `run`.
- `View.refresh` (seconds, 1 to 86,400; default None) runs each tile of the view again
  on a timer (a `dcc.Interval` per such tile; views without it get none).
- **About** opens the app's one dialog with the tile's title, its view's
  `description` and `link`, and its backend's title, `description` and `link` (all
  optional; a link is `http://`, `https://` or a path from `/`, else `as_backend`
  raises), each link opening in a new tab: a deep link to the source app.

## Info for readers

Three optional texts explain a cockpit to its readers. Each is plain text in the backend
declaration, never in a link, preset or recipe.

| Key | Where it is declared | On the screen | In reports and stories |
|---|---|---|---|
| `description` | a view | an (i) in the tile's title bar (a frameless tile: in its corner menu) | reports: a paragraph under the tile's heading |
| `help` | a control (at most 2,000 characters, `MAX_HELP`) | an (i) beside the control's label (a switch, an action: beside the control) | not written |
| `info` | an element, as the key `"info"` | an (i) in the element's head, beside its title | a paragraph under the element (reports, the story file and page) |

A click on an (i) opens a popover (dash-mantine-components `Popover`); a click elsewhere
or Escape closes it. A text longer than the popover's height (at most 60 % of the
window) scrolls inside it; an open popover holds the focus, so the arrow keys scroll it. A text of more
than 300 characters gets a wider popover. Without a text there is no (i). The kit draws no Mantine:
`kit.control_box(info=)` and `kit.render(info=)` take the function that draws the (i)
(`info(text) -> component`). The kit's own `info_mark` is a mark with a native tooltip;
`render` without `info` writes the text under the element, as an export does.

```python
{
    "key": "noise",
    "label": "Noise (%)",
    "kind": "slider",
    "min": 0,
    "max": 5,
    "help": "The standard deviation of the monthly growth around the trend.",
}
{"kind": "figure", "data": fig, "title": "Level", "info": "One point per month."}
```

## JSON-valued controls

`{"key": "pins", "label": "Pins", "kind": "json", "default": {}, "hidden": True}` holds a
JSON object or list (default `{}`): pinned values by key, a selection with its order,
anything a set of separate controls would spread out. Its value is coerced like any
other: an object or a list (or text holding one), at most 10,000 characters compact
(`core.controls.JSON_SIZE`) and 6 levels deep (`JSON_DEPTH`); anything else gives the
default and a note. An optional `validate(value) -> problem or None` checks it further
(a problem or an exception: the default and a note). It is kept in links and presets
(the reader takes objects and lists within those limits; `v` stays 1) and written by
`on_event` like any key. Usually `hidden`; one that is not is drawn as read-only text of
its JSON (never an editable text box).

## Sidebar

On a large window the sidebar always shows a rail of page icons at its left edge, like
VS Code's activity bar (56 px: each page's `icon`, else the first letters of its name;
the name on hover, the current page marked). The panel with the group controls opens
beside the rail (280 px, open at first) and folds away; the rail stays. A click on
another page's icon opens that page and leaves the panel as it is. A click on the
current page's icon folds or unfolds the panel.

Two layout icons in the header, like VS Code's, toggle the sidebar's panel and the
settings (in the drawer or docked, as chosen). Each sits on the side of its panel: the
sidebar's before the title, the settings' at the right end. An icon is filled while
its side is open. A page with no group controls for the panel has the rail alone and
no sidebar icon in the header.

On a small window there is no rail: the sidebar overlays the page, is closed at first,
and a burger opens it. Each choice (large window, small window) is remembered in the
browser (`localStorage`), never in links. The tiles widen with the room, and their
measured widths (`context["width_px"]`) follow.

`build(page_links="sidebar")` takes the page links out of the header (default
`"header"`: badges beside the title). On a large window the rail is then the page
navigation; on a small window the named page links show at the top of the sidebar,
above the group controls.

`build(regions={"q-1": "left"})` places groups by the app: group node id of the start
state -> region. Their controls show in that region on every page, in the order
given, even on a page that places none of their tiles: one global question set from
anywhere. The regions (`shell.regions.REGIONS`):

- `"left"`: the sidebar's panel, above the page's own groups.
- `"top"`: a band above the page's tiles; the groups side by side, their controls in a
  row.
- `"bottom"`: a panel under the page (the AppShell's footer, 220 px, scrolls), laid out
  as the top band. A third layout icon, next to the settings' icon, opens and
  shuts it, like VS Code's panel; it shows only when the app has a bottom region.
- `"right"`: the aside, above the docked settings. See "Settings panel".

`build(collapsed=["bottom"])` names the regions that start collapsed
(`shell.regions.COLLAPSIBLE`: `"left"` starts the sidebar's panel folded, `"bottom"` the
panel shut, `"right"` the aside as a rail; the top band does not collapse). The
viewer's choice for the sidebar and the bottom panel is kept in the browser
(`localStorage`), never in links, and wins on the next visit.

Example: `examples/random_walk/regions.py` (a group in each of top, bottom and right,
page icons, the bottom panel shut at first).

Regions are app data, like `pages=`: the backend, the state and the saved formats do
not know them. `build` raises on an id the start state lacks, a tile, an unknown
region, or a region in `collapsed` that cannot collapse; a link that drops the node is
named in its region. Their settings do not open in the drawer (the controls are in
their region already).

## Settings panel

A tile's (or a nested group's) settings open in a drawer over the page, or docked
beside it (the AppShell's aside, 360 px; the page narrows and the tiles' widths
follow), as the header's "Drawer | Docked" says. The choice is kept in the browser
(`localStorage`), never in links; switching it while settings are open moves them.
Docked, the settings collapse (`»`) to a rail on the right (44 px, large windows); the
rail's settings icon opens the last node's settings again, and a tile's opens its own.

With a `"right"` region the aside holds its groups on a large window, open from the
start (`build(collapsed=["right"])`: a rail). Docked settings show under the groups;
their `×` closes them and the groups stay. The `»` above the groups folds the whole
aside to the rail, whose `⚙` opens the groups again. Settings in the drawer leave the
aside as it is. On a small window the aside shows only with docked settings open.

Controls with a `section` are drawn in collapsible sections, and the first one opens.
A group or a view names the sections that start folded: `folded=["Table"]` (each name a
section of its controls; `check_backend` says otherwise). The first section not named
opens; with every section named, none opens. Where a viewer opens or folds a section
afterwards is kept in the browser, never in links or presets.

## Light and dark

The header's switch (☀ light, ☾ dark, Auto: the system's) sets Mantine's colour
scheme; the choice is kept in the browser (`localStorage`), never in links or presets.
Every view gets `context["theme"]`:

```python
{
    "scheme": "dark",
    "palette": {
        "background": "#242424",
        "surface": "#2e2e2e",
        "text": "#c9c9c9",
        "dimmed": "#828282",
        "border": "#424242",
        "grid": "#3b3b3b",
        "primary": "#1971c2",
    },
}
```

(`dash_cockpit.core.theme`, Mantine's default theme). A switch re-runs every tile (one
run per tile; the groups' shared steps do not depend on the scheme and stay kept), so a
project's figures and renderers can follow: a network drawn in its own dark theme, a
figure with `font_color=palette["text"]`. The kit's figures follow by themselves: in
the dark scheme a figure whose template is light (plotly's default, a white one or
none) is drawn with `plotly_dark` and transparent backgrounds (unless it sets its own
`paper_bgcolor`/`plot_bgcolor`); a figure with a dark template is left alone, and a
project renderer of `figure` gets the element as it is. Headless, downloads and
reports: light (`run_node(..., theme="dark")` to choose).

A project's element kinds follow without knowing the scheme when their colours are
Mantine's CSS variables, which switch with it:

| Variable | For |
|---|---|
| `--mantine-color-body` | the page's background |
| `--mantine-color-text` | text |
| `--mantine-color-dimmed` | secondary text |
| `--mantine-color-default-border` | borders, rules |
| `--mantine-color-default`, `--mantine-color-default-hover` | a neutral surface, and on hover |
| `--mantine-color-<colour>-text` | coloured text (`red`, `blue`, `orange`, ...) |
| `--mantine-color-<colour>-filled`, `--mantine-color-<colour>-light` | strong and light coloured fills |
| `--mantine-primary-color-filled` | the primary colour |

The example's `elements.py` uses them. The kit's Dash core components (sliders,
dropdowns) follow through their `--Dash-*` variables, set for the dark scheme in
`shell.style.STYLE`.

## Shared step per group

A group's `prepare(values, context) -> result` runs once per group node and distinct
values (the group's values in force; `context["node"]` is the group node's id), and every
tile under it gets the result as `context["shared"]`: data loaded or a model solved once
for the four tiles that draw it. A tile gets the result of the nearest group of its chain
with a `prepare` (a group without one in between is passed over); a nested group's
`prepare` sees its own values, not the outer group's result. A tile that owns a key
still gets its group's result, and re-runs when the group's values change. `prepare` is
pure: the results are kept in a bounded memo keyed by the group node and a hash of its
values (`dash_cockpit.core.Memo`, 32 entries, least recently used dropped), shared by
the tiles' parallel requests: the first computes, the others wait (at most 120 s,
`Memo(timeout=)`; then the tile gets a note). One that raises gives each waiting tile a
note and is logged once; the failure is not kept, so the next run prepares again. `reads=["n", ...]` names the keys `prepare`
depends on: it gets only those, and only a change of one of them prepares again (the
memo's key and the tiles' hash take only them); None (default): every key in force.
Headless, `run_node(..., memo=Memo())` shares the
steps across calls (without a memo each call prepares); a report and the app keep one
memo each. A tile without a group with a `prepare` gets no `shared` key.

## Layout templates

A group may declare layout templates: `layouts={name: rows}`, each row a list of area
names or one string of them (CSS `grid-template-areas`; `.` an empty cell, each area a
rectangle, at most 12 by 12):

```python
"groups": {"weights": {"label": "Weights", "layouts": {
    "dashboard": ["rows rows", "level shares"],
    "stacked": ["level", "shares", "rows"],
}}}
```

A tile is placed in the area its node's `area` names, else its view's `area`, else the
area named like its view's key; the first tile of an area takes it, the others (and the
tiles of no area of the template) follow in the grid of spans. A group node uses its
`layout` if its group declares that name, else the first template; a group with
several offers a choice (a page: at the top of the sidebar; a nested group: in its
settings), and the page redraws; the choice is kept in links. Without
templates, the grid of spans as before. Below 62em (`shell.page.TEMPLATE_BREAKPOINT`)
a template stands in one column, in the order its areas first appear. Nested groups
(bands) take templates too.

## Pages

Without `pages=`, the pages are the state's top-level groups (`/<group node id>`), and
tiles without a group sit on the first. With `pages=`, the app fixes them: groups say
what is shared, pages say what is drawn where.

```python
dash_cockpit.build(
    BACKEND,
    title="Scenario",
    start=START,
    pages=[
        {
            "id": "overview",
            "label": "Overview",
            "template": ["level summary"],
            "place": {"walk-2": "level", "walk-4": "summary"},
        },
        dash_cockpit.Page(
            "detail",
            "Detail",
            ["level level", "growth summary"],
            {"walk-2": "level", "walk-3": "growth", "walk-4": "summary"},
        ),
    ],
)
```

- `template`: rows of area names, as a group's layout template (one column below
  62em); `place`: the tiles by node id of the start state, one per area; `icon`
  (optional): a short text or an emoji (at most 8 characters) for the sidebar's rail,
  in place of the label's first letters. `build` raises on a page that cannot be read
  or places a node the start state lacks (or a group).
- A tile node may be placed on several pages: one node, the same values on each, and
  one run (the shell keeps each tile's elements by its run inputs, so a tile drawn
  again on another page or back on this one is not run again; Refresh runs it).
- The path `/<page id>` shows a page (else the first); the header's links (or, with
  `page_links="sidebar"`, the sidebar's on a small window) name the pages; a link's `page` names the page id. The state and the saved formats are those
  of today.
- The sidebar's panel shows the controls of every group node the page's tiles sit in, each
  once, in reading order (a group's own layout templates are not used on app pages).
- A placed node a link renamed or dropped is named in a note on its page; the tiles
  no page places are listed in a note on the first page. A report from a page holds
  the page's tiles.

Example: `examples/random_walk/pages.py`.

## Layout grid (optional)

`pip install dash-cockpit[grid]` (dash-snap-grid). `build(..., grid=grid.plugin(["board"]))`
names the pages whose tiles the viewer moves and resizes: app page ids, or without
`pages=` the top-level group node ids (`build` raises on an id that is no app page).

```python
from dash_cockpit import grid

dash_cockpit.build(
    BACKEND, title="Scenario", start=START, pages=PAGES, grid=grid.plugin(["board"])
)
```

- The tiles sit in a grid of 12 columns and rows of 24 px (gaps of 16 px), locked; the
  page's "Edit layout" switch unlocks them: drag a tile by its frame (inputs, buttons,
  menus and figures keep their clicks), resize it by its corner. A resized tile's
  `context["width_px"]` follows (the tile re-runs when its width crosses a step).
- A tile's place is its node's `pos: [x, y, w, h]` in cells, optional, kept in links (a
  value that is not four integers in range is dropped; `v` stays 1). Once a tile is
  moved, every tile of the page holds its place, so a copied link reproduces the page.
  A tile placed on several pages has one place.
- Without `pos`, the first places come from the page's template (its columns spread over
  the 12, each template row as tall as its tallest tile), else from the tiles' spans in
  reading order (span 1: 4 columns, 2: 8, `"full"`: 12) and heights (`auto` 11 rows,
  `tall` 15, pixels as many rows as they need); tiles without `pos` go below those with.
- Without the extra, such a page is drawn as without `grid=` (its template, or the grid
  of spans) under a note (`grid.MISSING`); nothing else changes.

Example: the board of `examples/random_walk/pages.py`.

The grid is a plug-in of the shell (`shell.plugins.GridPlugin`): the shell imports
nothing of it. Removing it: delete `src/dash_cockpit/grid/`, `tests/grid/` and the extra
`grid` (and dash-snap-grid in the `dev` group) in `pyproject.toml`, the grid import
tests in `tests/test_imports.py`, and `grid=` in the example; the shell's `grid=` option
may stay. The node field `pos` may
stay (read and kept, used by nothing else) or go (`core.state.is_pos`, `MAX_POS`, its
line in `core.saved._read_node` and its test).

## Presets (optional)

A preset is a named, pinned state (the frozen preset format, `v` 1). `build(...,
presets=presets.plugin(store))` adds a "Presets" button to the header; its dialog
saves the current state under a name, and lists, loads and deletes the store's presets.
A loaded preset replaces the whole state; the drawn controls follow. A store call that
raises (a custom store over a lost database, a `visible` function that fails) is logged,
and the dialog says the presets could not be listed, saved, loaded or deleted.

```python
from dash_cockpit import presets

store = presets.FileStore("presets", seed=[SHIPPED])
dash_cockpit.build(BACKEND, title="Scenario", presets=presets.plugin(store))
```

- `FileStore(root)`: one JSON file per preset, `<root>/<group>/<name>.json`. Group and
  name are made safe (letters, digits, `-`, `_`) and get the first 8 hex characters of
  their SHA-256, so `a/b` and `a_b` are two files. A path outside the root (a linked
  folder) is refused. A file that cannot be read is skipped and logged.
- Groups are opaque names (`"global"`, `"team:x"`, `"user:alice"`). `visible`,
  `writable_groups` and `save_group` are functions asked on each call, so they can read
  the request. Without them: with `COCKPIT_USER=alice` the viewer sees `global` and
  `user:alice` and writes `user:alice`; without a user the viewer sees `global` and the
  ungrouped presets and writes the ungrouped ones (one local user).
- `seed`: presets shipped with the app, shown first, read-only. Make one from a state
  with `core.saved.write_preset(state, backends, group=..., name=...)`; a project's own
  preset format becomes a state first, then a preset (no second format).
- A preset can say where it lands: `write_preset(..., page="detail", focus="walk-3")`.
  When it is loaded (in the dialog or the command palette), the app goes to that page
  and scrolls that tile under the header. `page` is an app page's id, `focus` a tile
  of the preset's state; one that is neither is dropped with a note. Both are optional
  keys of the preset format (`v` stays 1; an older reader ignores them). A preset
  saved in the dialog names neither, and links and recipes have no `focus`: a link
  already keeps its page, and a recipe is read by the report, not shown.
- `MemoryStore()`: every preset visible and writable, kept in the process.
- A preset is read with the limits of saved states on every load; what the limits
  change is named in the header.

Example: `examples/random_walk/app.py` (files in `presets/` there, or the folder
`PRESETS` names). Removing the plug-in: delete `src/dash_cockpit/presets/`,
`tests/presets/` and the preset import tests in `tests/test_imports.py`; the shell's
`presets=` option may stay.

## Command palette (optional)

`dash_cockpit.palette` is a plug-in of the shell: `build(..., palette=palette.plugin())`
adds a "Commands" button to the header. It, Ctrl+K or Cmd+K opens a searchable list:

- Pages: go to each page;
- Tiles: open the settings of each tile on the page shown (not of a tile whose settings
  would be empty: no control, no layout choice, no group key to own);
- Actions: copy the link, toggle the sidebar or the settings, choose the colour scheme,
  and the report dialog (with the report plug-in);
- Presets (with the presets plug-in): open the dialog, or load a preset.

Type to search; the arrow keys move; Enter runs the command; Escape closes the list.

A command is a mapping: `value` (unique), `label`, `group` (the heading it is listed
under) and exactly one action:

- `"click": id`: the browser clicks the component with this id (a string or a dict id);
- `"set": [id, property, value]`: the browser sets a property;
- `"run": function(state) -> (state or None, note)`: the server runs it; the state
  replaces the state store (None: no change), the note shows in the header.

A project adds its own commands with `palette.plugin(commands=function(state) -> list)`.
Another plug-in adds commands with a method `commands(state)` that returns such a list;
the palette asks each plug-in of `build` that has one (the presets and report plug-ins
do). A command that is not valid is left out and logged. Example:
`examples/random_walk/pages.py`.

```python
from dash_cockpit import palette


def mine(state):
    return [
        {
            "value": "help",
            "label": "Open the help",
            "group": "Project",
            "set": ["ck-url", "pathname", "/help"],
        }
    ]


dash_cockpit.build(BACKEND, title="Scenario", palette=palette.plugin(commands=mine))
```

## Plug-ins

`build` takes four optional plug-ins, one keyword each: `grid=`, `report=`,
`presets=` and `palette=`. The shell imports none of them (a test checks it). A plug-in is an object
with four methods (`shell.plugins.Plugin`), each called once at build:

- `head()`: HTML put into the index page's head (CSS, scripts), or `""`;
- `header()`: components for the header, beside the shell's own actions. A button made
  with `shell.plugins.header_button(label, icon, id=...)` shows its icon alone (the label
  as tooltip and `aria-label`) when the header's actions are narrower than
  `shell.style.HEADER_COMPACT`; past that, the actions scroll sideways, never shrunk;
- `dialogs()`: components at the layout's root (dialogs, downloads, stores);
- `register(app, cockpit)`: its callbacks; `cockpit` is the shell's context
  (`shell.context.Cockpit`): `backends`, `start`, `options`, the memo of shared steps,
  `pages(state)`, `page(state, pathname)`, `page_tiles(state, page)` and `title(node)`.

The layout grid also has `pages`, `unavailable` and `draw(...)`
(`shell.plugins.GridPlugin`). Every callback of a plug-in reads the state store
`ck-state`; one that writes it sends `kit.patch.changes(state, changed)`, a
`dash.Patch` of the nodes it changes. A plug-in may also have `commands(state)`: its
entries in the command palette.

## References

A group may declare one control of kind `ref` (at most one per backend, in a group;
`check_backend` says): its value names another group node of the same backend and
group, the reference, or `""` (none, the default). Every tile under the group gets

```python
context["reference"] = None | {
    "node": "walk-5",  # the reference group node
    "values": {...},  # the tile's values as if it sat under that node
    "shared": ...,  # the result of that chain's prepare, or None
}
```

- The values are resolved as if the tile sat under the reference node: its chain, then
  the tile's own values (its view's keys and the keys it owns) on top. So a log scale
  or an owned horizon applies to both, and only the group values differ: draw the
  reference beside the tile's own series and they compare.
- `shared` is the reference chain's shared step (the memo keyed by that group node and
  its values, shared with that group's own tiles); None without one.
- One level, no cycles: the reference's own reference is not followed, and a node of
  the tile's own chain is no reference. A value that names no such group gives None
  and a note under the tile (a link may have renamed it).
- The control is drawn as a choice of those group nodes, by title, and "None"; it is
  a value like any other: inherited, owned by a tile ("Own"), in links and presets,
  and written by `on_event` (a "Compare" action returns `{"compare": "walk-5"}`). An
  event never writes into the reference node.
- A tile re-runs when its reference's values or shared step change (they are in its
  hash). On app pages, the groups compared with are drawn in the sidebar after the
  page's own groups, so a baseline without tiles is edited there.

Example: `examples/random_walk/pages.py` (a scenario compared with a baseline).

## Quick start

```python
import json
import plotly.graph_objects as go
import dash_cockpit


def line(values, context):
    fig = go.Figure(
        go.Scatter(y=[values["start"] * 1.01**i for i in range(values["months"])])
    )
    return [{"kind": "figure", "data": json.loads(fig.to_json()), "title": "Level"}]


BACKEND = {
    "id": "demo",
    "title": "Demo",
    "groups": {
        "series": {
            "label": "Series",
            "controls": [
                {
                    "key": "months",
                    "label": "Months",
                    "kind": "slider",
                    "default": 24,
                    "min": 12,
                    "max": 120,
                    "step": 12,
                },
            ],
        }
    },
    "views": {
        "line": {
            "label": "Level",
            "run": line,
            "controls": [
                {
                    "key": "start",
                    "label": "Start",
                    "kind": "number",
                    "default": 100,
                    "min": 1,
                },
            ],
        }
    },
}

dash_cockpit.build(BACKEND, title="Demo").run()
```

Without a start state, each backend opens as one node of its first group with one tile per
view. `build([a, b], title=...)` takes several backends; `start=` a state; `exporters=`
house-style files for downloads; `max_width=` the widest the page's content is drawn, in
pixels, centred on a wider window (default 1600; None: the full width).

A backend that is slow to make can be lazy: `dash_cockpit.Lazy("amounts", make, "Amounts")`
(or `{"id": ..., "load": make, "title": ...}`) in place of the backend. `make()` is called
once, on the first visit of a page that needs it (copying a pinned link loads every
backend, and so does building without `start=`); one that raises draws a note on its page
and is tried again on a visit after 60 seconds (`shell.backends.RETRY`).

A view or shared step that raises draws a short note in its tile, and its traceback goes
to the log. In an app run with `debug=True` (where Dash shows its own errors), the note
also has a "Show error" fold-out with the traceback and a copy button. A normal
`app.run()` shows only the note, since a traceback can show paths or data. Reports and
stories never show it.

A backend's tests call `dash_cockpit.check_backend(dash_cockpit.as_backend(BACKEND))`.

The example: `examples/random_walk/` (`uv run python app.py`, or `two_series.py` for two
nested series). A click on the level sets the series' months; every tile of the group
follows. Its second page, the mix (`mix.py`, drawn with the element kinds of
`elements.py`), has a slider and a lock per walk inside a tile a whole row wide. It
shows the optional features: the group's `prepare` simulates the walks once per change
of the weights for its four tiles (each run logged: `mix: prepared`), the page is laid
out by a template (`dashboard`, or `stacked` from the page's settings), the headline is
a frameless tile holding a `columns` element, and the locks are one hidden `json`
control (walk -> the weight it was locked at).

## Write-back

`on_event(values, event, context) -> changes` on a view or a group answers a figure's
click, selection or zoom, an `action` button, a control's change, or a part of a
project's element. Each changed key is written into the nearest node of the tile's chain
that declares it; the drawn controls follow.

A view's `events` names the figure events it gets: `("click", "select")` by default;
`("click", "select", "relayout")` adds zoom and pan as `{"type": "relayout", "source":
<element id>, "data": <relayoutData>}` (the browser drops a figure's own `autosize`,
so a view that does not ask costs nothing until the user zooms). Actions and element
parts always reach `on_event`.

## Containers

`{"kind": "columns", "data": [[elements], [elements]], "widths": [1, 2]}` draws its
columns side by side (`widths`: optional, a positive number per column, their
proportions; in a tile narrower than 480 px, `shell.style.COLUMNS_MIN`, one column);
`{"kind": "stack", "data": [[elements], [elements]]}` one under the other. The parts are
drawn through the same renderers, a project's kinds included, and their events reach
`on_event` as anywhere (an element without an `id` gets the key
`<container key>.<part>.<index>`). Containers nest up to 4 deep
(`core.elements.MAX_NESTING`; deeper: a note); `check_element` checks what they hold;
downloads and reports write their elements in their place, column by column
(`core.elements.flatten`; a container's `title` first as text, its `caption` last). A
project kind of the same name replaces the container.

## Custom element kinds

A project draws kinds of its own: `build(..., elements={kind: fn})`, `fn(element, id) ->
component`, merged over the kit's renderers (a registry passed in, no global). `id` is
the element's id, `{"type": "ck", "node": <node>, "role": "item", "key": <element id>}`;
put it on the outer component. A kind no renderer knows, or a renderer that raises,
draws a note. Two elements of a tile with the same key get distinct ids: the later one's
key has a suffix `~2`, `~3`, and so on. `kit.RENDERERS` and `kit.COMPONENTS` are
read-only; add kinds through `build(elements=...)`. `data` is JSON-plain; keep a `table` on every element for downloads and
reports. The checks take the kinds: `check_backend(backend, kinds=["rows", "chips"])`,
`check_element(element, kinds=...)`. In reports, an element of a kind outside the
four is written as its `table` (none: skipped with a note), unless
`build_report(..., kinds={kind: fn(element) -> list of reportbuilder elements})` names it.

### Events from a custom element

One event shape for every part of a custom element:

```python
{"type": "element", "source": <element id>, "data": {"target": <sub-item>, "action": <verb>, "value": <value or None>}}
```

The renderer's contract:

- a part that emits carries the id `dash_cockpit.kit.part(id, target, action, *, on, drawn)`:
  the element's node and key, role `"el"`, and `target`, `action`, `on`, `drawn`;
- `on="click"`: a clickable component with `n_clicks=0` (`html.Button`, `html.Div`,
  ...); the event's `value` is None. `kit.button(id, target, action, children)`;
- `on="release"`: a component with a `value` (a slider with `updatemode="mouseup"`, a
  checklist, an input with `debounce=True`); `drawn` is the value it is drawn with
  (JSON-plain): the shell sends the event only when the value differs from it, so a
  redraw never echoes a `set` back;
- `on="drag"`: a `dcc.Slider` with `updatemode="mouseup"`; its `drag_value` sends events
  while it moves, its `value` one on release. While it is held, its tile is not redrawn
  (the shell keeps the tile in `ck-live` and the router skips it), so a re-render never
  fights the hand; the other tiles follow at once; on release the tile is redrawn with
  the backend's values. `kit.slider(id, target, value, min, max, step, *, action="set",
  updatemode="mouseup" | "drag")` builds either;
- the action names what a click does now (a lock that is locked: `"unlock"`); the
  backend answers with the changes, the tile redraws with the new values;
- `tip` text and the like stay in the browser (a `title` attribute); no event.

Rows of controls inside a tile (a slider and a lock per row) are such an element: see
`examples/random_walk/elements.py`.

## Reports

`pip install dash-cockpit[report]` (dash-reportbuilder, python-docx, python-pptx,
kaleido). A recipe names tiles in order with the pinned state they need; each tile runs
through `run_node(..., export=True)`, and its elements become report elements (figure:
an image, from the project renderer of its `export_kind` or kaleido; table; text; note:
a caption). A tile's heading is followed by its view's `description`, an element by its
`info`, each as a paragraph. A tile that cannot be shown is listed in a note at the end. Headless:

```python
from dash_cockpit import report

recipe = report.recipe(state, backends, page="walk-1", title="Monthly note")
data = report.build_report(recipe, backends, fmt="docx")  # or "pptx", "html", "pdf"
```

With app pages, pass them: `report.recipe(state, backends, page="overview",
pages=PAGES)` holds the page's tiles in the order of its template's areas. An unknown
page raises `ValueError`.

`report.read` reads a recipe from a file's JSON or a link token, with the limits of the
saved formats; `build_report` always reads its recipe that way. In the app,
`build(..., report=report.plugin())` adds the header's "Report": it lists every tile
page by page (an app page's in the order of its areas) with the page's checked, and
downloads the file in a chosen format. `report.plugin(kinds=...)` passes a project's
element kinds in reports to `build_report`. Without `report=`, there is no button.

## Stories

A story is a list of steps: a heading, a text, and a figure or a cockpit tile. As the
reader scrolls (or steps), the panel beside the text changes. The same steps give a Dash
page and one self-contained HTML file.

```python
from dash_cockpit.story import Step, Tile, app, to_html

steps = [
    Step("Where does the oil come from?", "Follow the crude oil upstream.", figure=fig),
    Step(
        "Two suppliers dominate",
        "About half.",
        tile=Tile("oil", "origins", {"highlight": ["Norway", "USA"]}),
    ),
]
app(steps, backends=BACKEND, title="Oil", cockpit="http://localhost:8050/").run()
to_html(steps, "story.html", backends=BACKEND, title="Oil")  # plotly="inline": offline
```

- A `Tile` is a backend's view with values; its `run` draws the step, so tables and
  text work too. With `cockpit=`, such a step links to the cockpit at that state.
- Modes (`mode=`, and a switch on the page unless `switch=False`): `swap` (a panel per
  step, faded in), `morph` (one chart, blended between the steps' figures by the scroll
  position; figures of the same structure morph, others are drawn on), `snap` (as
  swap, the page stops at each step) and `stepper` (Back, Next, the arrow keys).
- The address follows the step (`#step-3`, or a step's `anchor`); such a link opens
  the story there.
- Every step is drawn once, when the page or the file is made. The page has no
  callback; one script (`story/static/story.js`) serves the page and the file.
- `dash_cockpit.story.core` and `to_html` import no Dash. Examples:
  `examples/story_pocs/` (07 shows every mode).

## Packages

- `dash_cockpit.core`: controls, backends, elements, state, saved formats; standard
  library only.
- `dash_cockpit.kit`: control and element components in Dash core components, no Mantine.
- `dash_cockpit.shell`: the Mantine app (`build`); `shell.plugins`, the plug-in protocol.
- `dash_cockpit.report`: reports from recipes, no Dash (extra `report`); `report.plugin()`
  the shell's "Report" dialog.
- `dash_cockpit.grid`: the layout grid, a plug-in of the shell (extra `grid`).
- `dash_cockpit.presets`: named presets and their dialog, a plug-in of the shell; its
  stores and actions import no Dash.
- `dash_cockpit.palette`: the command palette, a plug-in of the shell.
- `dash_cockpit.story`: stories as a Dash page or one HTML file; its core and the HTML
  file import no Dash.

Design: the compute cockpit blueprint (v2) and the migration plan in `devdocs/design/`;
notes on dash-snap-grid from the earlier card-based design in `devdocs/archive/`.

## License

MIT
