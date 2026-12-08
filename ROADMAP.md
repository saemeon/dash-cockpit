# Roadmap
A cockpit for compute backends on Plotly Dash.

## In progress
- [ ] [Release 0.0.1](#release-001) (owner)
## Todo
- [ ] [Public repo clean-up](#public-repo-clean-up) (owner)
- [ ] [View state declaration](#view-state-declaration)
- [ ] [Refusal channel for prepare](#refusal-channel-for-prepare)
## Review
- [ ] [Stories](#stories)
## Ideas
- Header still scrolls at about 800 px with the sidebar open, even with icon buttons: a compact form for "Follow the defaults" and the Drawer/Docked choice, or move them into a menu
- Duplicate DOM id `ck-drawer-body` (Mantine names the drawer's body after the drawer): rename the shell's inner div
- The drawer's overlay covers the header, so "Docked" cannot be chosen while the drawer is open: a "Dock" button in the drawer's header
- A tile without controls still shows a settings button (the palette already leaves it out)
- Docs site: deploy it (mike) and link it from the README; split the README into pages (snippet markers); give `dash_cockpit.report` an `__all__`
- Bottom panel between the sidebars, like VS Code's (AppShell `layout="alt"` only with a bottom region; it also moves the header)
- Right region on small windows: let the right header icon open the aside when a right region exists (today no opener there)
- Keep the right aside's fold per browser, like the sidebar and the bottom panel
- Groups in the top band and bottom panel: a better layout for accordion sections (today a full row each)
- Palette: page icons in its page entries; an href or new-tab kind; recent commands first
- The (i) of an element without a title adds a head row above it: owner to judge the look
- Jobs (BP §8.2, a later item of the migration plan)
- Result cache (BP §8.2)
- Browser capture of tiles; needs a dash-capture change (target as `Input`) (BP §8.2)
- Cross-backend groups (BP §8.2)
- Several parents per node (BP §8.2)
- `Backend.migrate` (BP §8.2): decided A, no hook for now (2026-11-24); revisit when a backend first raises its version
- Re-saving an old link stamps the current `v` and keeps the unread old key, so the version note is lost (p4-docs finding, 2026-11-24)
- consumer A as a consumer (BP §10.6, optional)
- A story page inside `build(pages=...)`, so a story shares the cockpit's backends, theme and memo
- A saved story format (JSON with `v`), after the first real story
- References replace whole groups; no display keys or keys that follow the viewing tile (`core/state.py` `reference`) (consumer B's review of 2026-11-24, §C)
- A static (HTML, report) fallback and a schema check for custom element kinds; `story.to_html` now draws them as notes (consumer B's review §C4)
- Memo key without the group node id, so equal questions in two nodes are prepared once (`core/state.py` `_key`) (consumer B's review §C6)
- A reference question's own level ("Detail") is not aligned with the question's level, so route bars of two levels do not line up (consumer B level 3, 2026-11-25)
- A development mode with reload: the server kept serving old backend code until it was stopped and started again (consumer C, 2026-12-07)
- A breadcrumb element in the kit (path buttons and a close button); consumer C built it as a custom element kind `crumbs` (2026-12-07)
- A view with a variable number of rows (one row per open drill level) needs a `columns` container inside one tile today (consumer C, 2026-12-07)

## Topics

### Stories

#### Stories
done when: the owner has reviewed `dash_cockpit.story` (draft merged as 1fd5742, POCs in `examples/story_pocs/`) and decided its API, or asked for changes
- [ ] The story panel gives each figure of a step an equal share of 80vh and ignores the figure's layout height, so in consumer A's story (steps with a network plus ranked bars from one tile) the bars cover the lower part of the network (consumer A, owner approval 2026-11-24; does not block it). Proposal: a figure keeps its layout height and the sticky panel scrolls, or a step shows one figure per panel.

### Release

#### Release 0.0.1
done when: `pip install dash-cockpit==0.0.1` from PyPI imports on Python 3.10 to 3.14 (owner)
Decided 2026-12-08 (owner): the first version is 0.0.1; it contains the page rail and the tile callbacks fix; the `report` extra stays although dash-reportbuilder is not on PyPI (the README says so); the coordinator prepares everything locally and the owner pushes.
How it publishes: `.github/workflows/publish.yml` runs on a published GitHub release, runs the tests and prek, builds, and uploads with PyPI trusted publishing (OIDC). The version comes from the tag (setuptools-scm).
- [x] The package imports on Python 3.11 (`Options.elements` default; CI on main was red since 2026-11-25), with `tests/test_python_floor.py`
- [x] Tests as CI installs them on Python 3.10 to 3.14: 685 passed, 11 skipped each
- [x] Metadata: classifiers, Changelog and Issues links; README "Install"; `twine check` passes; the sdist holds no CLAUDE.md, ROADMAP.md or `devdocs/`
- [x] Merge "Permanent page rail" (5b3b8bd)
- [x] Merge "Tile callbacks trust the client less" (fecc14f)
- [x] On the merged main (5b3b8bd): 696 passed, 11 skipped on each of Python 3.10 to 3.14 as CI installs it; dev suite 739 passed; browser 3 passed; prek, `mkdocs build --strict`, `twine check` and the wheel import on 3.10, 3.11, 3.14 pass
- [x] CHANGELOG: `[0.0.1] - 2026-12-08` with the links; release notes in `tmp/release-0.0.1-notes.md` (untracked). If the release is on another day, change the date first.
- Q!: Do not push before "Public repo clean-up" is done?
  - why: the clean-up rewrites the history; a push before it publishes more text that must be removed again
  - options: done | later | drop
  - proposed: later, until the clean-up item is closed
- Q: Push main to GitHub and check that the workflows Test, Checks and Docs are green?
  - why: only a push proves the CI jobs; the release must not start from a red main
  - options: done | later | drop
  - proposed: later, after the two merges
- Q: Register the trusted publisher for dash-cockpit on pypi.org?
  - why: without it the upload step fails. On pypi.org: Account, Publishing, "Add a new pending publisher": project `dash-cockpit`, owner `saemeon`, repository `dash-cockpit`, workflow `publish.yml`, environment empty
  - options: done | later | drop
  - proposed: done before the GitHub release
- Q: Publish the GitHub release with the tag `v0.0.1`?
  - why: this starts the upload to PyPI, which cannot be undone (a version number can never be used again). Command: `gh release create v0.0.1 --title "0.0.1" --notes-file tmp/release-0.0.1-notes.md`
  - options: done | later | drop
  - proposed: later, after the push is green

#### Public repo clean-up
done when: no tracked file and no commit reachable on GitHub names another project of the owner or a local path, shown by a grep over all commits with 0 hits, and the owner has force-pushed (owner)
Owner request 2026-12-08, before the first release. Decided (owner): all project names go; the history is rewritten; the author email stays.
- [x] The blueprint (v1, v2), its reviews, the migration plan, a consumer's request note and the archive note moved to the hub
- [x] `devdocs/design/decisions.md`: the binding decisions D1–D9 in generic words
- [x] Roadmap, log, CLAUDE.md, three design notes, one test docstring and one example README reworded; consumers are "consumer A" to "consumer D"
- [x] History rewritten (main is a4c6721, 191 commits): grep over the messages and the file contents of every commit gives 0 hits. The old history is in `tmp/backup-2026-12-08-before-cleanup.bundle` (untracked).
- Q!: Force-push the rewritten main to GitHub?
  - why: this replaces the public history; every clone made before keeps the old commits, and GitHub can keep old commits in caches for a time
  - options: done | later | drop
  - proposed: done, after you have looked at the rewritten history

### View state

#### View state declaration
done when: a backend declares state that is not a user control without hidden `json` controls, with tests and a demo
Proposal from consumer C (2026-12-07), not planned yet. Its backend holds two pieces of state as hidden controls of kind `json`, written by `on_event`: the open drill-down path (`open`) and the node clicked last (`shown`). The state sits in the controls list beside real controls, and a cross-tile link goes through a shared hidden control.
Proposed: a `state` declaration per view or per backend, beside `controls`: key, default, scope (view or shared). `run` receives it; `on_event` returns updates to it.
Decided 2026-12-08 (owner): each state key says in its declaration whether it is part of the link and URL.
Decided 2026-12-08 (owner): `run` receives declared state inside `context`; the signature `run(values, context)` stays, so backends without state run unchanged.
- [ ] Design note in `devdocs/design/` before code: the declaration, how `run` and `on_event` see state, the link format
- [ ] The `state` declaration, with tests and a demo
- [ ] `check_backend` checks events: each key an `on_event` handler may write is declared (control or state) and its value kind fits (consumer C, 2026-12-07)
- [ ] `on_event` gets `shared` as well as `node`, so event handlers do not re-solve (consumer B's review §C3)

### Hardening
Plan: `devdocs/design/2026-11-23_hardening_plan.md` (owner answers H1–H7 in `devdocs/log.md`). All phases (0–4) are done (log 2026-11-23 and 2026-11-24).

#### Changes by node id
done when: a control change that arrives after a whole-state write dropped its node is dropped, not written into the neighbour node, shown by a regression test that fails on 08c8dc6
The page rail is merged (5b3b8bd), so this can start. Found by the consumer B's review §C8 and confirmed by a worker (probe on two_series: sync of walk-3.seed answers `Assign ["nodes", 3, "values", "seed"]`). Cause: `kit.patch.changes` addresses nodes by index, and a `dash.Patch` cannot be conditional.
Decided 2026-12-08 (owner): writers return changes `[{node, field, key, value}]` into a new store; one clientside callback applies them to `ck-state` by node id and drops a change whose node is gone. No saved format changes.
- [ ] Writers: sync, events, menu_item, own, choose_layout, presets, palette, grid
- [ ] The clientside apply and the test helper `applied`

### Backend contract
Findings and proposals from consumers on what a backend may declare and return.

#### Refusal channel for prepare
done when: `prepare` can return `Refuse(reason)`, shown as a plain note without traceback and kept like a result, and Refresh drops the kept results of a group, with tests and a demo

### Migration plan, step 10
Ports on demand, each only when a cockpit user asks. Plan: the migration plan (kept outside this repo), §1 step 10. The grid port is done.

#### Package loading
done when: `shell/packages.py` has `load_backends(names) -> (dict, failures)` with failure isolation and ported tests, and a demo loads backends by package name

#### Add-tile flow
done when: a viewer adds a tile at runtime through a form on the kit (from `_configurator.py`, with `fanout_params`), with tests and a demo
