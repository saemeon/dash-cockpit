# Log

Append-only. Format: `## [YYYY-MM-DD] decision|done|finding|revisit | title`.

## [2026-11-13] decision | Compute cockpit design replaces the card-based design
The design follows the blueprint (v2) with the owner decisions D1–D9 (§1.4). The card-based modules, their tests and the demo were removed without deprecation (D6, commit 6a0cc38). Their code is in git history.

## [2026-11-13] decision | React 19 through a private Dash API
dash-mantine-components 3 needs React 19. Dash reads `REACT_VERSION` only when `dash` is first imported, so `build` calls `dash._dash_renderer._set_react_version` (commit 52230ae). Gotcha in `devdocs/memory.md`.
revisit if: Dash offers a public way to set the React version.

## [2026-11-14] decision | App pages and references (D10, D11)
Pages are fixed by the app (`build(pages=...)`); the state and the saved formats do not change. References are group nodes named by a `ref` control, one level, no cycles. Details: `devdocs/design/cockpit_pages_and_references.md`, "Owner decisions".

## [2026-11-14] decision | Layout grid as an optional plug-in
The grid is `dash_cockpit.grid` (extra `grid`); dash-snap-grid left the base dependencies (commit 5bc9c88). The parked `_legacy/_packing.py` was deleted (commit 19e30fe). Only `grid/` and `shell/grid_hook.py` import dash-snap-grid.

## [2026-11-16] done | Migration plan status
Checked against the code and git log. Done: steps 1–7 and 11 here (commits 15a5185 to 23a98ba); steps 8 and 9 in consumer D's repo; of step 10, the grid port. Of the later items: compressed links (3ee76e8) and headless reports (`report.py`, no Dash, tested). Open: presets, package loading and the add-tile flow (ROADMAP, topic "Migration plan, step 10").

## [2026-11-16] decision | Migrated to the owner's repo conventions
Done with the project-setup migration. Labels: `hub: toolkit`, `kind: library`, `stage: alpha`, `naming reference: dash, dash-mantine-components`. New: ROADMAP.md, `devdocs/log.md`, `devdocs/memory.md`, `devdocs/architecture.md`, `.claude/settings.json` with `autoMemoryEnabled: false`, `.python-version`, `MANIFEST.in`.
CLAUDE.md rewritten (135 to 26 lines). Its module map ("Layout") and design rules → `devdocs/architecture.md`; callback and React gotchas → `devdocs/memory.md`; `_legacy/` (plan step 10) → ROADMAP item "Legacy presets". Dropped: "Docstrings numpy style, short and dry" (covered by the global Python rule).
Design documents: copied into `devdocs/design/` (moved out again on 2026-12-08, see the entry of that day).
Archive: `docs/archive/RESEARCH_NOTES.md` → an archive note (dash-snap-grid notes; moved out of the repo on 2026-12-08). Deleted, git keeps them: `docs/archive/ROADMAP.md` and `CONFIGURATOR_AND_EXPORT_PLAN.md` (status and plans of the removed card design, nothing open), `Brainstorming.md` (a pasted chat answer, no decision). README pointer updated.
ROADMAP: the plan's open steps become items; the plan's later items (BP §8.2) become Ideas; a new item for a test that guards the private React API.
Python: `requires-python >=3.10` stays; `.python-version` 3.13 for development (owner decision 2026-11-15). `MANIFEST.in` keeps the dev files out of the sdist. No auto-memory folder existed.
Not part of this migration: the tooling baseline (one item for all repos). No `.pre-commit-config.yaml` exists, so the lint command stays `uv run ruff check` (ROADMAP Ideas).

## [2026-11-16] done | Tooling baseline
The tooling baseline.
- prek config from the project template (builtin hooks, ruff-pre-commit v0.17.5 with `ruff-check --fix` and `ruff-format`, ty), new.
- ruff: `D`, `ANN`, `RUF`, `D417` added; tests ignore `ANN`, `D`; 95 → 0 errors.
- ty: 219 diagnostics, as on main.
- CLAUDE.md lint command is prek.
- Tests run in copies outside the repo, before (main) and after (branch): 322 passed → 322 passed.

## [2026-11-23] decision | No freeze and no pin of the internal parts for consumer A
consumer D and consumer A both use `Group.prepare`, references (`ref`) and pages (`Page`), which are internal under blueprint §5.0; that rule asks the owner to decide once two consumers depend on them. Options were: pin tagged versions in consumer A, freeze the three parts in §5.0, both, or neither. Owner choice (2026-11-23): neither for now. Consumer A keeps the editable checkout, and the owner accepts that a dash-cockpit change can break it.
revisit if: a dash-cockpit change breaks consumer A or consumer D.

## [2026-11-23] decision | Port the legacy presets now
The owner chose to port `_legacy/_presets.py` to `dash_cockpit/presets/` now instead of deleting it on 2027-02-13, because consumer A asked for named states. Preset files keep the frozen format (§5.5).

## [2026-11-23] done | Presets port (plan step 10)
Request of consumer A, with the owner's approval. `_legacy/_presets.py` → `dash_cockpit/presets/` (`store`, `actions`, `ui`); `_legacy/` and `tests/legacy/` deleted. A store keeps the frozen preset format (`v` 1, pinned by `write_preset`); no second format. File names: safe stem plus 8 hex of SHA-256 (`a/b` and `a_b` apart), root check, size cap (BP §7.3). Legacy tests ported (29 → 71 in `tests/presets/`, with the `a/b` vs `a_b` case, a linked folder outside the root, the golden preset file). Browser check on `examples/random_walk/app.py`: save, list with a read-only shipped preset, load, delete. Tests: 322 → 368 passed.

## [2026-11-23] decision | Presets: plug-in object, groups without a user
- `build(presets=presets.plugin(store))` takes the plug-in object (`header`, `dialogs`, `register`; the shell's `PresetsPlugin` protocol), so the shell imports nothing of `presets/` and needs no hook module like `grid_hook` (BP §4.3: on-demand modules register through `build` arguments). A bare store is refused.
- `FileStore` defaults without `COCKPIT_USER`: the viewer sees `global` and the ungrouped presets and writes the ungrouped ones. The legacy default (no user: nothing writable) made a local single-user cockpit (BP §1.5) unable to save. With a user, the legacy defaults stay.
- Store methods `keys`, `get`, `put`, `remove` (legacy: `list_presets`, `load`, `save`, `delete`); presets are plain dicts in the frozen format, the legacy `Preset` dataclass is gone.
- A loaded preset replaces the whole state (as a link does). The header's notes name only what the limits of saved states changed.
revisit if: a user wants to merge a preset into the current state, or a confirmation before delete.

## [2026-11-23] done | Guard test for the private React API, and one ruff format pass
`tests/shell/test_react_version.py` fails when `dash._dash_renderer._set_react_version` is missing or the page does not load React 19 (seen failing on two broken inputs; merge 8caad4f). `ruff format` over the code base (2fccd68, 82 files) so the prek ruff-format hook passes; ty keeps its known diagnostics. Tests: 322 before the presets and checks merges, 370 passed after the format.

## [2026-11-23] decision | Sidebar layout: placement as app data, no new state
The owner chose layout A (IDE style: page links and the question group on the left, tiles in the middle, tile settings on the right), with a left rail and placement as data.
- `build(regions={group node id: region})`, app data like `pages=` (D10): a backend stays unaware of layout, and the state and saved formats (link, preset, recipe) are unchanged (golden tests pass untouched). Keyed by node id, as `Page.place` is. Not a `Page` field: the groups show on every page, so they belong to the app, not to one page.
- Regions: `"left"` only (`core.pages.REGIONS`). "top" and "right" will be new values of the same mapping; no drag-and-drop, no general region system.
- Not called "pinned": "pinned" already means a link or preset written with every value (D8).
- The node is found by id in the state, never created: the ids come from the start state, so they stay stable. A group node with no tile under it would hold values nothing reads. A link that drops the node: the sidebar names it.
- `build(page_links="header" | "sidebar")`; default `"header"` keeps today's layout.
- The left sidebar collapses to a rail of page icons on large windows (kept per browser in `ck-sidebar`, as before); pages have no icon field, so the icon is the label's initials.
- The tile's Settings moved from the `⋯` menu to a `⚙` beside it (same id, role `menu`, key `settings`, as a band's gear): a component id is unique, so one place only.
revisit if: a page needs its own placed groups, or pages want real icons.

## [2026-11-23] done | Sidebar layout
Page links in the sidebar (`page_links="sidebar"`), groups on every page (`regions={...: "left"}`), the left sidebar collapses to a rail of page icons, the docked settings collapse to a 44 px rail and open on a tile's gear. `examples/random_walk/pages.py` uses all of it (scenario in the left region, a new "Baseline" page with the baseline's own level). Tests: `tests/shell/test_sidebar_layout.py` (10), `tests/core/test_pages.py` (regions); `test_settings_place` and `test_sidebar` now expect the rails. Browser check (1400×850 and 375×812, the pages example): links and the scenario's controls on the Baseline page; the burger collapses the left side to Ov/De/Bo/Ba icons, kept after a reload, an icon opens its page, its name on hover; Docked: right rail on load, the gear opens the panel (360 px), `»` collapses it, the rail's gear reopens it; Drawer: the aside leaves; phone width: the sidebar hides; no console errors. Tests: 370 → 381 passed. ty: 219 → 224 diagnostics, kinds main already has (`dict` passed for `State`, `Page | None`).

## [2026-11-23] done | Sidebar layout (layout A)
Owner chose layout A (IDE style) after comparing five layouts. Merged e66bf39: `page_links="sidebar"`, `regions={node_id: "left"}` ("top" and "right" later as new values), a left rail of page icons and a right settings rail opened by a tile's gear. Tests 370 → 381 passed after the merge; saved formats unchanged.

## [2026-11-23] decision | Hardening plan: owner answers H1–H7
Plan: `devdocs/design/2026-11-23_hardening_plan.md` (six agent reviews of 4f2f52a).
- H1: optional keys may be added under link/preset/recipe v1, if old readers can ignore them; today's v1 gets a full golden fixture.
- H2: one page model; group pages become `Page` objects at `build`.
- H3: breaking renames now (alpha): `page_by_path`, `CONTROL_KINDS`/`ELEMENT_KINDS`, `exporters=`, a narrower `core.__all__`.
- H4: dash-reportbuilder is optional in CI; report tests skip there with a visible reason.
- H5: ty gets a per-rule baseline now; diagnostics are fixed in the files phase 2 rewrites.
- H6: the core stays inside dash-cockpit; a blocked-Dash test keeps the split possible (E8).
- H7: a server-side state store only on demand.
revisit if: a consumer needs Dash-free core (H6), or a link exceeds the 16,000-character cap (H7).

## [2026-11-23] done | Hardening phase 0: gate
Merged 464f835. CI installs without dash-reportbuilder (report tests skip with a reason, H4) and with the grid extra, and runs prek with a per-rule ty baseline (`ty-baseline.json`, H5). `publish.yml` runs tests and prek before building. New checks, each seen failing once: a smoke test of every `__all__` name, a full golden v1 link (H1), a blocked-Dash core test (H6). The kaleido test retries; ruff excludes `tmp/`. Only a push can prove GitHub Actions.

## [2026-11-23] done | Hardening phase 1A: core and report fixes
Merged 4d821b5. Huge numbers coerce to the default instead of raising (OverflowError); `on_page` ends on parent cycles; pinned links, presets and recipes pin the group defaults a tile reads (D8); reports honour app pages and refuse an unknown page (D10); the memo keeps no failed `prepare` and times out a wait; `resolve` notes a node whose `v` differs from its backend's version; tests cover the contract-violation paths. Each fix has a regression test seen failing first. Open: the shell's report dialog with app pages, and the memo timeout in the UI (phase 2).

## [2026-11-23] done | Hardening phase 1B: kit, export and presets fixes
Merged 0985834. A bad kind or a failing dark figure draws a note; element ids are unique in a tile (a repeated key gets `~2`, `~3`, so its events carry the suffixed key); a malformed CSV table is logged and skipped; a failed lazy backend is retried after 60 s; a failing preset store gives a message; `RENDERERS` and `COMPONENTS` are read-only. After the three merges: 532 tests passed and prek passes (ty against the baseline, after one typing fix).

## [2026-11-23] done | Stories: dash_cockpit.story (draft)
Owner asked for scrollytelling in Dash. Seven POCs in `examples/story_pocs/` (README: comparison and recommendation). Owner chose (2026-11-23): a subpackage with a Dash-free core, an HTML export and a Dash app; a step shows a figure or a cockpit tile (`Tile`: backend, view, values, drawn by `run`); no saved story format yet. Built `dash_cockpit.story` with four modes (swap, morph, snap, stepper) on one script and CSS, shared by the page and the file. Checked in the browser pane: jumps in mixed order in each mode, deep links, hover after swaps, the cockpit link, the HTML file (CDN and inline; `file://` in headless Chrome). 15 story tests; the full suite and prek pass.

## [2026-11-23] decision | No saved story format yet
A story is Python for now. A JSON format would be frozen once written (with `v`, golden fixtures, a reader with limits), so it waits for the first real story (consumer A).
revisit if: a story must be saved, shared or edited outside Python.

## [2026-11-23] done | Hardening phase 2, step 1: one options object
`build` reads its keywords once into a frozen `shell.options.Options`; `layout(options, failures)` and the callbacks take it. 554 -> 565 tests.

## [2026-11-23] decision | Hardening phase 2, step 2: one plug-in protocol
Plug-ins are objects with `head`, `header`, `dialogs`, `register(app, cockpit)` (`shell/plugins.py`); the grid adds `pages`, `unavailable`, `draw`. One keyword each (`grid=`, `report=`, `presets=`), no generic list. `grid.plugin(pages)` and `report.plugin()` replace `grid=[...]` and the automatic Report button; report became a package (`report/ui.py` the dialog); `shell/grid_hook.py` deleted. Without dash-snap-grid, `grid.plugin` still draws its pages as usual under `grid.MISSING`. An AST test keeps `shell/` free of on-demand modules. 565 -> 587 tests.
revisit if: a plug-in needs a hook the four methods do not give (phase 3: regions, command palette).

## [2026-11-23] done | Hardening phase 2, step 3: shell split
`callbacks/` (routing, tiles, settings, actions; `inputs`), `clientside.py`, `tile`, `page` (one grid fallback `in_grid`), `nav`, `panels` (with the former `settings.py`), `style`; frame.py, settings.py, callbacks.py deleted. ty baseline 223 -> 127. Browser check of the pages example and the presets dialog. 590 tests.

## [2026-11-23] decision | Hardening phase 2, step 4: one page model (H2)
Without `pages=`, each top-level group is a `Page` with `group` set, made from the state in force (not once at build), so a link with other top-level groups keeps working as before. `Cockpit.pages/page/page_tiles` serve every page feature; the page callback has one branch. 593 tests.

## [2026-11-23] decision | Hardening phase 2, step 5: core keeps the contracts
Regions moved to `shell/regions.py`. H3 renames done: `page_by_path`, `CONTROL_KINDS`, `ELEMENT_KINDS`, `exporters=`. `core.__all__` holds what backends and consumers use; dash-cockpit's own packages may also use the names listed in `tests/test_imports.py::LIBRARY`, each with its reason. Deviation from the plan: the palette stays in the core (the owner's coordinator session's call, option (a)). Reason: `context["theme"]` is part of the run contract; views read it on screen, in reports, in stories and in `check_backend`, which run without the shell. `core/theme.py` is plain data (no Dash, no Mantine, covered by the core import test), documented in architecture.md (48d5af2); the shell copies none of its values and derives any Mantine-specific part from it. 614 tests.
revisit if: the shell needs a dmc theme object (derive it from `core.theme`), or a view needs a palette other than Mantine's default.

## [2026-11-23] finding | Dash drops a superseded callback answer
Two quick changes of two controls: Dash sends the second `sync` call before the first answers and discards the first answer; the second call lists only its own control as triggered, so the first change was lost (seen in the browser). `sync` now writes every drawn control that differs from what the store would draw.

## [2026-11-23] done | Hardening phase 2, step 6: no lost updates
State writers send `kit.patch.changes(state, changed)`: a `dash.Patch` per changed node, a `values` key or a field at a time; the whole state when nodes were added, removed or moved. `group_body` ends on a cycle of parents. Regression tests seen failing first. 625 tests.

## [2026-11-23] done | Hardening phase 2, step 7: no stale bodies (BP §6.4)
Tile, refresh and timer write `result` `{hash, body}`; the clientside `SHOW` copies the body in only while the hash is the tile's current `resolved.hash`. A page change clears `ck-live`. The width stays in every hash: which views read it is unknown before they run. 629 tests.

## [2026-11-23] done | Hardening phase 2, step 8: report kinds and 1A follow-ups
`report.plugin(kinds=)` passes a project's report kinds to `build_report` (the Dash renderers of `build(elements=)` are not report writers). The report dialog lists tiles by `Cockpit.pages`, app pages in the order of their areas. A tile memo wait over the timeout draws a note. 633 tests.

## [2026-11-23] done | Hardening phase 2, step 9: docs and ty
README (plug-in section) and architecture.md updated; ty baseline 223 -> 112 diagnostics. Consumers: consumer A needs `exporters=` and `page_by_path`; consumer D 28 tests pass unchanged.

## [2026-11-23] done | Stories: review fixes
Merged 457e52e. NaN in figures is written as null (strict JSON); `story.app` takes `theme` and `name` like `layout`, Dash options go to `dash=`, and a test keeps the two alike; each figure is written once in the HTML file; notes per figure, a limit on the wait for plotly.js, keys, snapping and the address scoped to their story, panels drawn near the active step; clear ValueErrors for non-text step fields and figures that are not JSON-plain. Each fix has a regression test; a browser test covers two stories on one page.

## [2026-11-24] done | Hardening phase 2 merged
Merged `claude/harden-shell-8a5b29` (1a53455) and the story fixes (d19786e) into main; no conflicts. After the merge: 642 tests passed (96% coverage), prek passes (ty against the baseline). consumer A was told the renames (`exporters=`, `page_by_path`) and the opt-in `report=report.plugin()`. Open, noted in memory.md: a Patch addresses nodes by index; a short sync window after an event; the width stays in every hash.

## [2026-11-24] done | Layout icons like VS Code's
Owner asked for VS Code's sidebar toggles. Two icons at the right end of the header: `ck-toggle-left` collapses the sidebar to its rail and opens it (it replaces the large window's burger; the small window keeps its burger), `ck-toggle-right` closes the settings if they show, else opens the node open last where `ck-place` says. Each icon is filled while its side is open (`clientside.LAYOUT_ICONS`, CSS masks in `style.ICONS`, so they follow the colour scheme). Tests 642 → 644, both seen failing first; prek passes. Browser check: both icons toggle and fill, in the drawer and docked; no console errors.

## [2026-11-24] decision | Errors on screen only in debug
Owner asked to see a failing tile's error, since the analysts are the developers. This revisits blueprint §6.6 (review finding 25: "no traceback on screen", because error text can leak paths or data in a shared cockpit). Owner choice: follow Dash's rule. In an app run with `debug=True`, a failing view, shared step or renderer shows a "Show error" fold-out with the traceback and a copy button under its note; a normal run shows the note only, as before. The traceback travels as the note's `detail`; reports and stories ignore it. Tests 644 → 647, each new one seen failing first; prek passes; browser check on a demo with a failing view (debug): fold-out and traceback shown, no console errors.
revisit if: an app needs the details outside debug (a `build` option), or a deployment runs with debug on.

## [2026-11-24] done | Info buttons (hardening phase 3)
View.description in an (i) popover in the tile's title bar, Control.help beside the control's label, an element's `info` in its head (shell: `tile.info_button`, a dmc Popover). The kit stays without Mantine: `control_box(info=)` and `render(info=)` take the function that draws the (i); `render` without it writes the text under the element. Reports write the description under a tile's heading and each `info` under its element; stories write `info` under the element. Saved formats unchanged (v1, golden fixtures pass). Checks: 665 passed, prek clean, browser check in light and dark.

## [2026-11-24] decision | The (i) is a function the kit takes, a Mantine popover in the shell
The kit must not import Mantine, and a CSS popover in the kit is clipped by scrolled tiles and the drawer. So the shell passes `tile.info_button` (a portal popover); the kit's own defaults are a native tooltip (controls) and text under the element (elements, as in exports).

## [2026-11-24] decision | No view description in stories
A story step has its own heading and text; the view's description would repeat or contradict the author. Reports write it under the tile heading.

## [2026-11-24] finding | A new Control field widens a ty baseline diagnostic
`Control(**{**_asdict(item), ...})` gave one baseline diagnostic per field type; a new field added one more and failed the gate. `dataclasses.replace` removes all of them (14 baseline entries gone).

## [2026-11-24] done | Flat settings icon and Settings in the tile menu
The ⚙ emoji is a flat sliders icon (a CSS mask in the text colour, `style.SETTINGS`, `tile.icon`) on tiles, bands, the docked rail and the settings hint; the shell's (i) uses the same style (`style.INFO`). "Settings" is the first entry of a tile's ··· menu (id key `open`, a second input of `open_settings`); this reverses the earlier choice of the settings only on the button. Checks: 671 passed, prek clean, browser check in light and dark.

## [2026-11-24] done | Regions top, bottom and right, build(collapsed=), the bottom panel icon, Page.icon
`build(regions=)` takes top (a band above the tiles), bottom (the AppShell footer, toggled by a third header icon, state in `ck-panel`, local) and right (the aside, above the docked settings). `build(collapsed=)` names the regions that start collapsed. `Page.icon` stands in the rail for the initials. Example `examples/random_walk/regions.py`. 657 tests pass; checked in the browser.

## [2026-11-24] decision | The right region shares the aside with the docked settings
Groups on top, settings under them; the aside is open or a rail on large windows, never shut; `×` closes the settings only, `»` folds the aside. `panels.is_open` reads the settings panel's style, so an aside open for the groups is not "settings open". Initial collapse is one keyword, `collapsed`, so `regions` stays a plain mapping.

## [2026-11-24] finding | The AppShell footer spans the full width; right groups unreachable on small windows
Mantine's default layout puts the footer under the navbar and the aside, unlike VS Code's panel; `layout="alt"` would fix it but moves the header too. On small windows the right groups show only with docked settings open. The right fold is not kept per browser.

## [2026-11-24] done | Command palette plug-in
`dash_cockpit.palette`, `build(palette=palette.plugin())`: Ctrl+K, Cmd+K or the header's "Commands" opens a Modal with one searchable Select over the pages, the page's tile settings, the shell's actions and the plug-ins' commands. Shell change: only the `palette=` keyword. Example: `examples/random_walk/pages.py`.

## [2026-11-24] decision | Palette commands are mappings with one of click, set, run; plug-ins add them with `commands(state)`
A command is `{value, label, group}` plus `click` (an id the browser clicks), `set` ([id, property, value] through `set_props`) or `run` (a server function `state -> (state or None, note)`). Reason: mappings keep presets and report free of a palette import (nothing outside `presets/` imports it, and the reverse is kept too); click and set reuse the shell's own controls, so the palette needs no shell callback and no new shell ids. The hook is one optional method, `commands(state)`, on the plug-ins `build` already holds, plus `palette.plugin(commands=)` for a project; no registry.

## [2026-11-24] finding | A Select with an always-open dropdown takes Escape before the Modal
In the palette, Escape in the Select did not close the Modal (the combobox handles the key). The head script closes the Modal on Escape in the Select (capture listener). Also: Mantine Menu items are not in the DOM while the menu is closed, so the palette's `click` falls back to `set_props(id, {n_clicks})`, which Dash accepts for dict ids.

## [2026-11-24] finding | The Browser pane denies clipboard writes
`dcc.Clipboard` copies after the server's answer, outside the click; in the Browser pane this logs `NotAllowedError: Write permission denied`, from the header icon as from the palette. Not a palette fault; check in a normal browser if it matters.

## [2026-11-24] done | Hardening phase 3 merged
Merged into main: info buttons and the flat settings icon (4a4fd57, a ty fix a0b3907), regions and page icons (59b6671), the command palette (f8fd6a1); the error fold-out (b8d7ee6) before them. Conflicts in `kit/renderers.py`, `shell/callbacks/tiles.py`, `core/elements.py`, `shell/panels.py`, `shell/style.py` and `architecture.md`: both sides kept. After the merges: 709 tests passed, prek passes. Browser check: pages example (10 (i) buttons, settings icons, layout icons, Ctrl+K opens the palette) and regions example (top, bottom and right regions, bottom icon, page icons in the rail); no console errors. No breaking change for consumers.

## [2026-11-24] done | Phase 3 follow-ups from consumer A
The (i) popover scrolls a long text (at most `min(60vh, 480px)`, 420 px wide above 300 characters) and takes the focus when it opens. The header's plug-in buttons (report, presets, palette) show as icons with a tooltip when the header's actions are narrower than 1000 px (`shell.plugins.header_button`, a CSS container query, no callback). The palette lists no settings for a tile whose settings would be empty (`shell.panels.has_settings`). Example: the pages example's context line and report button.

## [2026-11-24] decision | Plug-in header buttons share `shell.plugins.header_button`; the CSS, not a callback, hides their labels
The helper sits in `shell/plugins.py`, the protocol's module, which every plug-in may import (the shell still imports no on-demand module). Reason: one look and one compact rule for every header button, and the plug-in protocol stays unchanged (`header()` still returns components). A container query on `#ck-header-actions` hides `.ck-label`, so the width that counts is the space left beside the title and the sidebar, not the window's.

## [2026-11-24] finding | `justify-content: flex-end` makes a scrolling row's overflow unreachable
Overflow goes out at the start edge, which a scroll bar cannot reach. Use `margin-left: auto` on the first child for right alignment in a row that may scroll.

## [2026-11-24] decision | Browser tests with Playwright, not dash_duo
One CI step installs a matching Chromium (`playwright install --with-deps chromium`); no chromedriver to match and no dash[testing] dependency set. Console errors, page errors and keyboard shortcuts are first-class. Group `browser`, marker `browser`; no pytest-playwright plugin.

## [2026-11-24] done | Hardening phase 4: browser smoke test
`tests/browser/test_browser_smoke.py` checks the pages example in headless Chromium (tiles, sidebar rail, drawer and docked settings, scheme, presets, Ctrl+K palette, (i) popover, no console errors) and the regions example (loads, no console errors). CI job `browser` in test.yml installs Chromium; without Playwright or its browser the tests skip with a reason. Seen failing on a JS error in clientside.SIDEBAR and on a console.error in clientside.SCHEME.

## [2026-11-24] finding | Escape does not close an (i) popover; duplicate id ck-drawer-body
The browser test found: Escape leaves an (i) popover open (focus stays on the target; Mantine closes on Escape in the dropdown), against info_button's docstring. Mantine names the drawer's body `ck-drawer-body`, the same id as the shell's inner div.

## [2026-11-24] done | Hardening phase 4: CHANGELOG and docs site
CHANGELOG.md (keep-a-changelog, Unreleased: hardening phases 0 to 3 and the breaking renames). mkdocs site: the README and the CHANGELOG included (pymdownx.snippets), an API page of each package's `__all__` (mkdocstrings); `.github/workflows/docs.yml` runs `mkdocs build --strict`. Four `Raises` paragraphs became numpydoc sections so the strict build passes. Checks: strict build 0 warnings, 709 tests passed, prek passes. Only a push can prove the workflow; no deploy job yet.

## [2026-11-24] decision | Backend.migrate (E11): the version note, no hook
Owner chose option A of `devdocs/design/2026-11-24_backend_migrate.md` (commit fd413f5): `resolve` keeps the note on a node whose `v` differs from its backend's version; `Backend` gets no `migrate` hook. Reason: the blueprint's trigger (a renamed key whose value must survive) has not happened, and no consumer has raised `version` above 1. The test of an older node `v` exists since phase 1A (`test_resolve_notes_a_node_written_under_another_version`).
revisit if: a backend first raises its `version`, or a renamed key must keep its value.

## [2026-11-24] finding | A re-saved old link claims the new backend version
`core.saved._written` keeps keys the backend no longer declares and writes the current `v`. A link written under an older version and saved again under a new one loses the version note; the old key stays unread. Bears on `Backend.migrate` (note `devdocs/design/2026-11-24_backend_migrate.md`).

## [2026-11-24] done | Hardening phase 4 and the phase 3 follow-ups merged
Merged into main: consumer A's follow-ups (e6f09e4), the browser smoke test (bcba291), CHANGELOG, docs site and the migrate decision (47ac94d); no conflicts. The smoke test then opened the settings of the example's new context line (no controls); it now opens the level tile's, and checks that Escape closes an (i) popover (the follow-ups fixed the Escape the smoke worker saw fail). After the merges: 717 tests passed, `pytest -m browser` 2 passed, prek passes, `mkdocs build --strict` passes. Only a push proves the new CI jobs (browser, docs). The hardening plan's phases 0–4 are done.

## [2026-11-25] done | Folded sections and preset landing (consumer A)
Two requests of consumer A (owner approval 2026-11-25). Folded sections: `Group.folded` and `View.folded` name sections that start folded; the first section not named opens (none if all are named); the drawer's inherited sections fold as their groups say (`core.state.folded_sections`); `check_backend` reports a name that is no section. Preset landing: `write_preset(..., page=, focus=)`; on load (dialog or palette) the shell's `ck-landing` sets the path and scrolls the tile under the header, again while the page draws. Tests 717 → 725 (each new one seen failing first); `pytest -m browser` 2 passed; prek and `mkdocs build --strict` pass. Browser check on the pages example: the "Compare" section starts folded; the palette's "Load preset: Seed 4: growth" opens /detail with the growth tile scrolled as far as the page allows; no console errors. The dialog path is covered by a wiring test.

## [2026-11-25] decision | Landing keys only on presets
`page` and `focus` are optional keys of the preset format (v stays 1, decision H1; golden fixture `preset_v1_landing.json`). Links keep their page (`page` already) and get no `focus`; recipes are read by the report, not shown, so they get neither. A preset saved in the dialog names neither: the dialog has no notion of a focus, and recording the current page would change what loading an existing preset does. A `run` of a palette command may return a landing as its third item (`palette.commands.run` returns three items now).
revisit if: a link must scroll to a tile, or users want saved presets to return to their page.

## [2026-12-08] decision | View state: link membership per key
For the proposed `state` declaration (consumer C, roadmap item "View state declaration"), the owner decided that each state key says in its declaration whether it is part of the link and URL. Alternatives not taken: always in the link like controls; never in the link. Not built yet.

## [2026-12-08] decision | The left sidebar keeps its page rail when the panel is open
Owner: like VS Code's activity bar. The panel beside the rail shows only the left region's groups; the rail is the sidebar's only page navigation. A click on the current page's icon folds and unfolds the panel; another icon goes to that page. An app without a left region has the rail only, and no left layout icon. Scope: the left sidebar on large windows; small windows and the right aside are unchanged. Not built; roadmap item "Permanent page rail".

## [2026-12-08] decision | View state: `run` receives state inside `context`
Owner: declared state reaches `run` as a field of `context`; the frozen signature `run(values, context)` stays and backends without state run unchanged. Alternatives not taken: state merged into `values` (key clashes); a new signature `run(values, state, context)` with a new version (touches every consumer). Not built; roadmap item "View state declaration".

## [2026-12-08] decision | Three items promoted to Todo
Owner promoted: "Tile callbacks trust the client less" (consumer B's review §C7 with §C8 folded in), "View state declaration" (with the ideas "`check_backend` checks events" and "`on_event` gets `shared`" folded in as subtasks), "Refusal channel for prepare" (consumer B B6). Reason for the order: §C7 is the only probed correctness hole; view state removes consumer C's hidden `json` controls; the refusal channel ends consumer B's restarts for fixed data.

## [2026-12-08] decision | Page rail: the page's own controls stay in the panel; `page_links` keeps its name
Owner, on two questions of the rail worker. The panel beside the rail holds the left region's groups and the page's own groups, as today; "controls only" meant no page links. The rail stands alone only on a page whose panel would be empty. Alternative not taken: only left-region groups in the panel, the page's own controls in a new band (every app without a left region would change). `build(page_links="sidebar")` keeps its name: no header badges, the rail on a large window, named links in the burger's sidebar on a small one. Alternatives not taken: rename to `"rail"`; remove `page_links`; badges always.

## [2026-12-08] finding | Positional patches can write into a neighbour node; `drawn` puts a value into a component id
A worker, checking the consumer B's review §C8 against 08c8dc6. (1) `kit.patch.changes` addresses nodes by index: on two_series, a sync of walk-3.seed answers `Assign ["nodes", 3, "values", "seed"]`; if a whole-state write that drops a node (preset load, palette run, link) reaches the browser first, the patch lands on the next node. (2) `kit.ids.part(..., drawn=value)` puts `json.dumps(value)` into the id: the part remounts on each value, and 5000 numbers give a `drawn` of 28 890 characters, sent with every events request. No way to reach another state through `drawn` was found.

## [2026-12-08] decision | Changes by node id as its own item; `drawn` gets a length limit
Owner. Positional patches: changes addressed by node id and applied clientside, as the item "Changes by node id", after the page rail is merged (file overlap). Alternatives not taken: a structure revision counter (same cost, only drops the late patch); leave as is. `drawn`: `kit.ids.part` refuses a value over a length limit, the id shape stays. Alternatives not taken: take `drawn` out of the id (changes the public id shape; revisit if the remount shows as a problem); leave as is.

## [2026-12-08] decision | Idea "CHANGELOG.md and an mkdocs site" dropped
Owner. Both exist since hardening phase 4 (`CHANGELOG.md`, `mkdocs.yml`, log 2026-11-24). The deploy of the docs site stays as its own idea.

## [2026-12-08] finding | The package did not import on Python 3.11
`shell.options.Options.elements` had the mappingproxy `RENDERERS` as its dataclass default. Python 3.11 refuses an unhashable default at class creation, and a mappingproxy is hashable only from 3.12; 3.10 checks only list, dict and set. So only 3.11 failed, and the Test workflow on main was red since 2026-11-25 (run 45574557668: 20 collection errors; the other matrix jobs were cancelled). Fixed with a `default_factory`; `tests/test_python_floor.py` refuses such a default on any Python (seen failing on 3.13 before the fix). After the fix, as CI installs it: 685 passed, 11 skipped on each of Python 3.10, 3.11, 3.12, 3.13 and 3.14.

## [2026-12-08] decision | First release: 0.0.1, with the report extra kept, pushed by the owner
Owner. Version 0.0.1 (not 0.1.0 or a pre-release). It contains the page rail and the tile callbacks fix. The `report` extra stays in the metadata although dash-reportbuilder is not on PyPI, so `pip install dash-cockpit[report]` fails until it is published; the README says so. Alternatives not taken: release without the extra; publish dash-reportbuilder first. The coordinator prepares locally; push, the trusted publisher on PyPI and the GitHub release are the owner's steps (roadmap item "Release 0.0.1").

## [2026-12-08] done | Tile callbacks trust the client less
Merged as fecc14f (commits 2d20437, 7601192). The tile, refresh and timer callbacks key a tile's kept body by a hash the server makes from the state it runs on; of the client's `resolved` data only the width and the colour scheme are read. The request id is out of the key. `kit.ids.part` refuses a `drawn` over 200 characters (`MAX_DRAWN`). Regression tests in `tests/shell/test_tile_trust.py`, `tests/kit/test_kit.py`, `tests/shell/test_element_events.py`. On the branch: 733 passed, browser 2 passed, prek passes. Positional patches (§C8) moved to the item "Changes by node id".

## [2026-12-08] done | Permanent page rail merged; the look waits for the owner
Merged as 5b3b8bd (commit e3ad98d). On a large window the sidebar's rail of page icons always shows, the panel of group controls opens beside it, and the current page's icon folds it. On the merged main: 739 passed, browser 3 passed, prek and `mkdocs build --strict` pass; 696 passed, 11 skipped on each of Python 3.10 to 3.14 as CI installs it. The item stays in Review until the owner has judged the look.

## [2026-12-08] done | Permanent page rail reviewed
The owner judged the look in the browser (pages example from main at 99e0fa8: the rail beside the open panel, the current page's icon folds and unfolds it, no console errors) and accepted it. Merged as 5b3b8bd; numbers in the entry above. Not looked at by eye: the regions example and a small window (the browser smoke test covers both).

## [2026-12-08] decision | The public repo names no other project and no local path
Owner, before the first release. The design blueprint (v1 and v2), its five reviews, the migration plan, a consumer's request note and the archive note moved to the hub; this repo keeps the binding decisions D1–D9 in `devdocs/design/decisions.md`. In the files that stay, consumers are "consumer A" to "consumer D" (the key is in the hub). CLAUDE.md holds the rule for new text. The history is rewritten so that old commits carry none of it. Alternative not taken: generic wording only, nothing moved (about 400 lines in 15 files, and little of the blueprint would remain).

## [2026-12-08] done | History rewritten for the public repo
The local main was replaced by a rewritten history (git-filter-repo in a separate clone): the development files (`devdocs/`, `ROADMAP.md`, `CLAUDE.md`, old archive notes) are gone from every old commit and come back as one commit (a4c6721); six commit messages and four text lines were reworded; commit ids cited in the roadmap, this log and two design notes were mapped to the new ids. Checks on the new main: 191 commits; a grep for project names and local paths gives 0 hits in the messages and 0 commits with a hit in the file contents; 739 tests passed; prek, `mkdocs build --strict` and `roadmaps --check` pass. The two merged worker branches and their worktrees were removed. Not done: the force-push (owner). An old clone, the local reflog and GitHub's caches can still hold the old commits.
