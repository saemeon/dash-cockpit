# dash-cockpit

hub: toolkit
kind: library
stage: alpha
naming reference: dash, dash-mantine-components

A cockpit for compute backends on Plotly Dash: controls as data, groups of shared settings, pinned links.

## Commands
- Setup: `uv sync --group dev`
- Tests: `uv run pytest -q`
- Browser tests: `uv run playwright install chromium` once, then `uv run pytest -m browser` (headless; skipped with a reason without the browser)
- Lint: `uv run prek run --all-files` (ruff, ruff-format, ty)
- Example: in `examples/random_walk/`, `uv run python app.py` (port from `PORT`, default 8050); `two_series.py`, `pages.py` and `regions.py` are further apps.

## Facts
- Read `devdocs/memory.md` before larger tasks. Packages and mechanisms: `devdocs/architecture.md`.
- Binding owner decisions: D1–D9 in `devdocs/design/decisions.md`; D10 (pages) and D11 (references) in `devdocs/design/cockpit_pages_and_references.md`. The full blueprint ("BP"), its reviews and the migration plan are in the hub: `raw/design/2026-11_dash-cockpit-design/`.
- This repo is public. Its files and commit messages name no other project of the owner and no local path: write "consumer A" (the key is in the hub folder above) and put such detail in the hub.
- Load-bearing import rules (tested in `tests/test_imports.py`): `core/` is standard library only; `report/__init__.py` imports no Dash; `shell/` imports no on-demand module (grid, palette, presets, report, story); only `grid/` imports dash-snap-grid. Plug-ins reach the shell through `build(grid=, report=, presets=, palette=)` (`shell/plugins.py`).
- Load-bearing: the saved formats (link, preset, recipe) and the run signature `run(values, context) -> list[Element]` are frozen. Golden fixtures in `tests/core/golden/`, `tests/shell/golden/` and `tests/report/golden/`. A change needs a new `v` and a reader for every older one.
- Everything from a link or preset is validated: limits in `core.saved`, coercion that never raises.
- `story/`: stories (Dash page and one HTML file); `story.core` and `story.html` import no Dash (tested).
- `presets/` is an optional plug-in: nothing outside it imports it (tested); `build(presets=presets.plugin(store))` wires it.
- The shell is tested through Dash's update endpoint (`tests/shell/`).
- The shell is UI: check UI changes in a real browser with the example.
- Python floor `>=3.10` for users; development runs on 3.13 (`.python-version`).
- `MANIFEST.in` keeps CLAUDE.md, ROADMAP.md, `devdocs/` and `.claude/` out of the sdist.
