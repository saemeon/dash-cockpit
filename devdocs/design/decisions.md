# dash-cockpit: binding owner decisions

The design blueprint (v2, cited as "BP" with its section numbers in code comments, tests
and the log), its reviews and the migration plan are kept outside this repo. This page
holds what binds work here. D10 and D11 are in `cockpit_pages_and_references.md`.

| # | Decision |
|---|---|
| D1 | Sharing = groups: flat nodes with an optional `parent`; nothing is shared by default; the nearest group wins. No fixed levels, no page state object, no level on a control. |
| D2 | The shell is built on dash-mantine-components. A small kit without Mantine stays. |
| D3 | An existing dashboard of a consumer stays self-contained: dash-cockpit does not require a consumer to move to it. |
| D4 | A consumer implements the backend contract. It does not host the cockpit. |
| D5 | Only the saved formats (link, preset, recipe) and the run signature `run(values, context) -> list[Element]` are frozen. Everything else may change in stage alpha. |
| D6 | One repo: a fresh core, a ported shell. Old modules are deleted when replaced. The root `__init__` is lazy. |
| D7 | The examples in `examples/` are self-contained, with their own synthetic backend. They depend on no other project. |
| D8 | A link reproduces the view exactly by default (pinned: full values). A sparse link that follows the defaults is an option. |
| D9 | A consumer's own viewer need not use `dash_cockpit.kit`. A backend depends on dash-cockpit at most for tests (`check_backend`); a backend can be a plain mapping that imports nothing of dash-cockpit. |

## Postponed, with the trigger that brings each back (BP §8.2)

The postponed items are Ideas in `ROADMAP.md`: jobs, a result cache, browser capture of
tiles, cross-backend groups, several parents per node, `Backend.migrate`.

## Rules that the code cites

- BP §4.3: the import rules, tested in `tests/test_imports.py`.
- BP §5.0, §5.5: what is frozen; the saved formats.
- BP §6.4: no stale bodies; a tile's body is shown only for the hash it ran for.
- BP §7.3: preset file names are a safe stem plus 8 hex of SHA-256, under a checked root.
