# dash-cockpit hardening plan (2026-11-23)

Goal: a well separated, pluggable and robust cockpit. A heavy refactor is allowed (owner, 2026-11-23). Stage alpha: breaking changes are allowed; the saved formats stay frozen.

Sources: six read-only agent reviews of main at 4f2f52a, run on 2026-11-23:
1. layering and separability;
2. plug-ins and public API;
3. design-to-code drift and state model;
4. robustness and security (with a probe script);
5. tests and tooling (coverage and CI measured);
6. research: existing Dash layout and palette components, and libraries that overlap dash-cockpit.

Findings marked [V] were checked in the code or by running it. Unmarked items are judgement.

## Verdict
- **Keep building.** No maintained library covers the core together: views and controls as data, groups with a cached shared step, references, the whole state as one JSON object, and headless Office reports. Vizro (Dash, v1.0) covers about a third. Its control model differs, and it has no references, presets or reports. Keep the shell on dmc AppShell: it already has header, navbar, aside and footer slots with collapse. No docking or palette component works on Dash 4.5 with React 19 and dmc 3.
- **The bottom layers hold [V].** The core imports only the standard library, and a test enforces it per file. The report path is headless. There is one run path (`run_node`). Ids are never derived from values. The link, size and path limits are sound.
- **The shell is the weak part.** It has four plug-in mechanisms, and `build` keywords are threaded through three signatures. `callbacks.register` is one 675-line closure, and `frame.py` has 951 lines with four concerns. There are two page models, and the shell imports on-demand modules by name.
- **There are real bugs [V].** A crafted link blanks the app. A malformed state can hang a thread. Changes can be lost, and a stale tile can overwrite a newer one. Pinned links do not pin group-default fallbacks, which breaks D8. Reports ignore app pages (D10).
- **No check runs before a release [V].** CI has been red since at least 2026-05-04, because dash-reportbuilder is a path source. The release workflow publishes without tests. No browser test runs the 6 clientside callbacks.

## Decisions for the owner
| # | Question | Proposal | Owner (2026-11-23) |
|---|---|---|---|
| H1 | May optional keys be added under link/preset/recipe v1 (span, layout, area, pos and json values already were), or does each need a new `v`? | Allow optional keys under v1. Log the decision and freeze today's v1 with a full golden fixture. | optional keys OK in v1 |
| H2 | One page model: normalise group pages into `Page` objects at `build`? | Yes. Every page feature then exists once. | one model |
| H3 | Breaking renames at alpha: `pages.page_of` → `page_by_path`; `KINDS` → `CONTROL_KINDS`/`ELEMENT_KINDS`; `build(renderers=)` → `exporters=`; a narrower `core.__all__`. | Yes. The consumers use only `build`, `kit.button` and `kit.slider`. | rename now |
| H4 | How should CI get dash-reportbuilder? | A git source in CI, or publish it. The owner pushes; agents never push. | make it optional in CI: CI runs without reports, report tests skip there |
| H5 | ty (224 diagnostics): fix them, or a baseline? | A per-rule baseline now. Fix in phase 2, where the files are rewritten anyway. | baseline now, fix in refactor |
| H6 | Core installable without Dash (E8)? | Not now. Add a blocked-import test so it stays possible. | not now, keep possible |
| H7 | A server-side state store with a short id in the URL (Shiny's idea; removes the 16,000-character link limit)? | Later, in phase 3, when a link gets too long. | later, on demand |

## Phase 0: a gate before anything else (S, one worker)
- CI green: dash-reportbuilder is optional in CI (H4): CI installs without it, and the report tests skip there with a visible reason; install the grid extra so the grid tests run; run prek with the ty baseline (H5).
- Release gate: `publish.yml` runs pytest and prek before `uv build`; first git tag.
- A smoke test that imports every name in each `__all__`.
- Kaleido flake (`test_report.py:258`): retry in the fixture, or assert pictures only when kaleido succeeds.
- A full golden v1 link with layout, span, pos, area, page, a json value and a ref value (after H1).
- A blocked-Dash import test for the core (H6).
- `tmp/` excluded from ruff, so a format run never touches untracked files.

## Phase 1: bug fixes with regression tests (S each, two workers, disjoint files)
Worker A, core and report (`core/`, `report.py`):
- Overflow on huge numbers: `controls.py:252,402` catch `OverflowError`; `saved._plain_scalar` rejects integers above 2**53 [V].
- `on_page` (`state.py:796`) gets a visited set [V].
- D8: pinned links also write the group-default fallback keys that a node reads (`saved._written`) [V].
- D10: reports honour app pages, refuse an unknown page, and keep the page's tile order [V].
- `Memo`: do not keep failures (or evict them on Refresh); add a wait timeout.
- A note when a node's `v` differs from the backend's version.
- Tests for the contract-violation paths at `state.py:606-612,725-730`.

Worker B, kit, export and presets (`kit/`, `shell/export.py`, `shell/backends.py`, `presets/`):
- Renderer guard: `dark()` inside the `try`; check that `kind` is a `str` (`renderers.py:243,254`) [V].
- Unique element ids in `render_elements` [V].
- CSV download: guard each element (`export.py:27`).
- Lazy backend load: retry with a cool-down (`backends.py:31,50`).
- Preset store calls caught broadly, with a message (`presets/actions.py`, `ui.py`).
- `RENDERERS` and `COMPONENTS` as read-only mappings.

## Phase 2: the structural refactor (M–L, sequential, one worker at a time in `shell/`)
1. **One options object.** `build(...)` validates once into a frozen `Options` (layout: `page_links`, `regions`, `max_width`; plug-ins; renderers), passed to `layout` and `register`. This ends the threading of keywords through three signatures.
2. **One plug-in protocol.** For example `head`, `header`, `dialogs`, `register`, with presets as the model. Grid and report move to it (`build(grid=grid.plugin(pages))`, `build(report=report.plugin())`). Delete `grid_hook.py`. A test checks that nothing in `shell/` imports an on-demand module. No generic `plugins=[...]` registry.
3. **Split the shell.**
   - `callbacks.register` → `register_routing`, `register_tiles`, `register_settings`, `register_actions`, sharing one small context; the JS strings go to `shell/clientside.py`.
   - `frame.py` → `tile.py`, `page.py`, `nav.py`, `panels.py`, with one grid-fallback helper.
4. **One page model (H2).** Group pages become `Page` objects at `build`; the `page` callback loses its second branch.
5. **Core keeps only contracts.** Regions (`as_regions`, `in_region`) and the Mantine palette move to the shell. `pos` stays as a tolerant saved-format field. `core.__all__` is narrowed, and the shell, plug-ins and report use only exported names (an AST test). Renames per H3.
6. **No lost updates.** State writers return `dash.Patch` updates of one node's `values`, not the whole state. Every callback re-validates `ck-state` on entry, or at least walks it with visited sets (`group_body`).
7. **No stale bodies.** Send the hash with each body; apply it only when it equals the current `resolved.hash` (§6.4, never built). Clear `ck-live` on a page change. Leave the width out of the hash for views that do not read it.
8. Element kinds reach the report (`build(elements=)` passes `kinds=` to `build_report`).
9. Update `architecture.md` and the README; fix the ty diagnostics in the rewritten files (H5).

## Phase 3: features on the new structure (M each)
- **Regions "top" and "bottom" (and "right")** on AppShell's header and footer slots: new values of `regions`; the app decides placement and initial collapse. Viewer-side layout (drag-and-drop) only on demand; revisit flexlayout-dash or dmc's resizable AppShell (dmc issue #757) then.
- **Command palette** as a plug-in on dmc `Modal` + `Combobox`, opened by a keyboard shortcut, over pages, presets and actions. No new dependency. dash-kbar is stale; dmc does not expose Spotlight.
- **`Page.icon`** for the rails.
- Later, on demand: a server-side state store (H7); config files for backends in Vizro's style; typed parameters in Param's style as a check on the control schema.

## Phase 4: quality
- One browser smoke test (Playwright or `dash_duo`, marker `browser`, in CI) on the pages example: load; burger → rail; gear → docked panel; scheme switch; presets dialog; no console errors.
- CHANGELOG (keep-a-changelog), `mkdocs.yml`, `mkdocs build --strict` in CI.
- Decide `Backend.migrate` (E11) and test an older node `v`.

## Order and workers
Phase 0 (one worker) → phase 1 (workers A and B in parallel) → phase 2 steps 1–4 (one worker: shell structure) → steps 5–9 (one worker; step 5 can run beside it, because it touches only `core/` and the import tests) → phase 3 (palette and regions are separate plug-ins and can run in parallel) → phase 4. Each worker commits on its own branch; the owner approves each merge. Consumer A is told about every API change.
