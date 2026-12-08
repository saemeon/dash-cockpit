# Changelog

All notable changes to dash-cockpit are documented here. The format is
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.0.1] - 2026-12-08

The first release on PyPI: the hardening of the compute cockpit (phases 0 to 4) and the
features built beside it. The breaking changes concern projects that used dash-cockpit
from git.
The earlier history (the card-based design and its replacement) is in git only.

### Breaking changes for consumers

- `build(renderers=)` is now `build(exporters=)`.
- `core.pages.page_of` is now `core.pages.page_by_path`.
- `core.KINDS` is now `CONTROL_KINDS` (control kinds) and `ELEMENT_KINDS` (element
  kinds).
- The layout grid is a plug-in: `build(grid=grid.plugin(["board"]))` replaces
  `build(grid=["board"])`.
- Reports are a plug-in: the "Report" button shows only with
  `build(report=report.plugin())`; it is no longer added automatically.
- Presets are a plug-in: `build(presets=presets.plugin(store))`; a bare store is
  refused.
- `dash_cockpit.core.__all__` holds only what backends and consumers use. The other
  names of the core modules serve dash-cockpit's own packages and can change without
  notice.
- The sidebar is 336 px wide on a large window with its panel open (rail 56 px and
  panel 280 px; before: 280 px in all). `shell.nav.NAVBAR_WIDTH` is that sum.
- `build(page_links="sidebar")` no longer draws the named page links in the sidebar on
  a large window: the rail of page icons is the navigation there. A small window keeps
  them.

### Added

- Sections that start folded: a group's or view's `folded=[section names]`; the first
  section not named opens (`check_backend` checks the names).
- Preset landing: `write_preset(..., page=, focus=)`; a loaded preset (dialog or
  palette) opens its page and scrolls to its tile. Optional keys under preset `v` 1.
- Presets: `dash_cockpit.presets` (`FileStore`, `MemoryStore`, a dialog to save, load
  and delete named states). Presets keep the frozen preset format (`v` 1).
- Sidebar layout: `build(page_links="sidebar")`, groups placed in regions with
  `build(regions={node_id: region})` (regions `left`, `top`, `bottom`, `right`),
  `build(collapsed=)` for regions that start collapsed, and `Page.icon` for the
  sidebar's rail.
- Header icons that toggle the sidebar, the settings and the bottom panel, filled while
  their side is open.
- Info buttons: `View.description` in an (i) popover in the tile's title bar,
  `Control.help` beside the control's label, an element's `info` in its head. Reports
  write the description and each `info` as text.
- "Settings" as the first item of a tile's menu, and a flat settings icon that follows
  the colour scheme.
- In an app run with `debug=True`, a failing view, shared step or renderer shows its
  traceback in a fold-out under its note.
- Command palette: `dash_cockpit.palette`, `build(palette=palette.plugin())`; Ctrl+K or
  Cmd+K searches the pages, the tile settings, the shell's actions and the plug-ins'
  commands.
- Stories: `dash_cockpit.story`, steps of text with a figure or a cockpit tile, as a
  Dash page or one self-contained HTML file (draft; no saved story format).
- `report.plugin(kinds=)` passes a project's element kinds to the report writer.
- `resolve` notes a node whose `v` differs from its backend's version.
- Plug-ins share one protocol (`head`, `header`, `dialogs`, `register`) and one keyword
  each in `build`.
- Checks: a smoke test of every `__all__` name, a full golden v1 link, a test that the
  core imports no Dash, a guard test for the private React API, and a per-rule ty
  baseline in CI.

### Changed

- The sidebar's rail of page icons always shows on a large window, like VS Code's
  activity bar, and the panel with the group controls opens beside it. The current
  page's icon folds and unfolds the panel. A page with no group controls for the panel
  has the rail alone and no sidebar icon in the header.
- `kit.ids.part` refuses a `drawn` value longer than `MAX_DRAWN` (200 characters as
  JSON), since the value is part of the component's id and travels with every event
  request. A renderer that passed an element's whole data as `drawn` now draws a note.
- `build` reads its keywords once into a frozen options object.
- Without `pages=`, each top-level group becomes a `Page` (one page model).
- Regions moved from the core to the shell (`shell/regions.py`).
- The sidebar's layout icon sits at the header's left end, before the title; the
  settings' icon stays at the right end.
- The shell is split into modules (`callbacks/`, `tile`, `page`, `nav`, `panels`,
  `style`, `clientside`).
- State writers send only the changed nodes (`dash.Patch`), so two quick changes no
  longer overwrite each other.
- A tile copies a new body only while its hash is the tile's current hash, so a late
  answer does not show a stale body.
- The report dialog lists tiles by the app's pages, in the order of their areas.
- Without `COCKPIT_USER`, a `FileStore` lets the viewer save ungrouped presets.
- `RENDERERS` and `COMPONENTS` are read-only.

### Fixed

- The package imports on Python 3.11 (`shell.options.Options.elements` had a
  mappingproxy as a dataclass default, which only 3.11 refuses).
- The tile, refresh and timer callbacks key a tile's kept body by a hash they make from
  the state they run on, not by the hash the client sends. A crafted request could pair a
  hash with another state and get, or plant, a body for it. An answer's hash is now the
  hash of the state it ran on.
- The request's id (`X-Request-ID`) is no longer part of the key of a tile's kept body.
  Behind a proxy that sets it, every request ran the tile again.
- A huge number coerces to the default instead of raising `OverflowError`.
- `on_page` and `group_body` end on a cycle of parents.
- Pinned links, presets and recipes pin the group defaults that a tile reads.
- Reports honour the app's pages and refuse an unknown page.
- The memo keeps no failed `prepare`, and a wait for it times out; a tile whose wait
  times out draws a note.
- A bad element kind or a failing dark figure draws a note instead of an error.
- Element ids are unique in a tile: a repeated key gets `~2`, `~3`.
- A malformed CSV table is logged and skipped.
- A failed lazy backend is tried again after 60 s.
- A failing preset store gives a message.
- In stories, NaN in figures is written as `null`, and each figure is written once in
  the HTML file.
- In the palette, Escape closes the dialog also from the search field.

### Removed

- `dash_cockpit._legacy` and `tests/legacy/` (the presets were ported).
- `shell/grid_hook.py` (the grid is a plug-in).
- The automatic "Report" button (see `report.plugin()`).

[Unreleased]: https://github.com/saemeon/dash-cockpit/compare/v0.0.1...HEAD
[0.0.1]: https://github.com/saemeon/dash-cockpit/releases/tag/v0.0.1
