# Backend.migrate (E11): options

Status: decided 2026-11-24, option A (owner: "A: keep note, no hook"). Hardening plan, phase 4: "Decide `Backend.migrate` (E11) and
test an older node `v`".

## What the design says

- Blueprint §8.2, later items: `Backend.migrate(values, from_v)`, trigger "the first
  change that coercion cannot absorb (a renamed key whose value must survive)"; "the
  recorded `v` per node makes it possible".
- Blueprint §9, E11: "no migrations"; change trigger "a breaking change in a backend";
  effort S; touches `core/state.py`, `as_backend`.

## What the code does today (main at fc214fb)

- `Backend.version` (int, default 1) is "recorded with saved values; raise it when a
  saved value's meaning changes" (`core/backend.py`).
- A pinned link, preset or recipe writes `v = backend.version` on each node
  (`core.saved._written`). The readers (`read_state`, `decode_link`, `read_preset`,
  `read_recipe`) keep a node's `v`; they do not know the backends.
- `resolve` adds a note for each node of the chain whose `v` differs from its backend's
  version: `"f-1: written under version 3 of F, now version 1"`
  (`core/state.py`, phase 1A; test `tests/core/test_hardening.py`).
- Coercion absorbs most changes: a value no longer allowed falls back to the default
  with a note; an unknown key never reaches a view.
- Finding: `_written` keeps unknown keys and stamps the current version. So a link
  that is opened under a new version and saved again claims the new version, the old
  key stays as an unread value, and the note is gone. Under option A this is how the
  user loses an old value. Under option B the migration must run before this writer.
  Checked 2026-11-24: a node `{"old": 5}` at `v` 1 under a backend at version 2 with
  control `new`: `resolve` gives the note; `pin` writes `v` 2 with `{"new": 1, "old": 5}`;
  `resolve` of that gives no note.

No consumer (the random_walk example and two projects) has raised `version` above 1, and
none has asked for a migration. The §8.2 trigger has not happened.

## Options

| | Option | Effort | Impact |
|---|---|---|---|
| A | Keep the note, no hook. Close E11 until the trigger happens. The test of an older node `v` exists (`test_resolve_notes_a_node_written_under_another_version`). | none | Nothing changes for consumers. A renamed key falls back to its default, with a note. |
| B | Optional hook `Backend.migrate(values, from_v) -> values` (a plain function, also a key of a plain-mapping backend). One core function `state.migrate(state, backends) -> (state, notes)` calls it for each node whose `v` is lower than the backend's version, then sets `v`. The shell calls it after each reader (start state, link, preset load); `report.read` takes backends or the report calls it. | S (about 60 lines, 3 to 4 call sites, tests with an older `v`) | New optional field on `Backend`; saved formats unchanged (golden fixtures pass). Errors in the hook must not raise (note, values kept). Version moves only forwards: a newer `v` keeps the note. |
| B' | As B, but the hook gets the node kind too: `migrate(values, from_v, node)` (view or group key). | S | A rename in one view's controls does not touch a group's key of the same name. Differs from the blueprint signature. |
| C | Data, not code: `Control.renamed_from = ("old_key", ...)`; coercion reads an old key when the new key is missing. | XS to S | Covers renames only, needs no version. A changed meaning of a value (unit, scale) is not covered. Adds a field to `Control` (not a frozen contract). |
| D | As B, but applied in `resolve` and in `_written` instead of after the readers. | S | No shell change, but two places must stay in step, and the stored state keeps the old values until a link is written. |

## Proposal

A now: the design's own trigger has not happened, and no consumer needs it. The test of
an older node `v` that phase 4 asks for exists since phase 1A. Revisit when a backend raises
`version` because a key is renamed or a value's meaning changes; then B (with the
node, B') at load time, because it runs once per load and keeps `_written` honest.

If the owner wants the hook now: B', with the test that an older node `v` is migrated,
gets the current `v`, and a link written afterwards keeps the migrated values.

## Decision

2026-11-24, owner: option A. `resolve` keeps the version note; `Backend` gets no
`migrate` hook. The finding above becomes a roadmap idea.

Revisit if: a backend first raises its `version`, or a renamed key must keep its value.
