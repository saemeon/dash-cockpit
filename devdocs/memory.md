# Memory

Gotchas, quirks and "deliberate, not a bug". Curated: rewrite entries as things change. Under about 100 lines.

## Callbacks and stores
- Every callback reads the state store `ck-state`.
- A tile's `resolved` store is drawn empty, and the router fills it. A store drawn full would not run the tile.
- Changes from outside a control (events) raise `ck-rev`. The drawn controls then follow the store.
- State writers return `kit.patch.changes(...)`, a `dash.Patch` addressed by a node's place in `nodes`. A writer that adds, removes or moves nodes must send the whole state (`changes` does so); never patch by position after such a change.
- A callback with `allow_duplicate` outputs runs on load only with `prevent_initial_call="initial_duplicate"` (`move_settings`: the rail of a stored "docked"). Dash then lists it as `prevent_initial_call=False`.
- A node's controls drawn twice (sidebar and drawer) would clash by id: `open_settings` refuses a node placed by `build(regions=)`, and the page callback leaves those out of the page's groups.
- A grid move writes `pos` into `ck-state` but re-runs nothing: `pos` is in no hash and no page signature. Deliberate.
- `clientside.SIDEBAR` takes the sidebar's panel as empty only when `ck-navbar.children` is `[]`; `null` (not drawn yet) counts as filled, so the first draw does not jump. `draw_page` must send a list for the panel.
- The current page's icon in the rail has a pattern id (`nav.RAIL_CURRENT`), since it is drawn by a callback; each page draw makes a new one with `n_clicks` 0, which `clientside.RAIL` ignores.

## React 19 (private Dash API)
- dash-mantine-components 3 (Mantine 9) needs React 19.
- Dash offers only the `REACT_VERSION` environment variable, read when `dash` is first imported. So `build` calls `dash._dash_renderer._set_react_version(...)` (`shell/app.py`).
- This is a private API. Check it on each Dash upgrade. `tests/shell/test_react_version.py` guards it: the function exists, and a built app serves React 19.
