# dash-cockpit: pages over one state, and reference nodes (design note)

Status: proposal, for the owner to decide before anything is built (2026-11-14).
Source: the requests of a consumer, features (2) and (8). Reference: the design
blueprint (v2, kept outside this repo), dash-cockpit as built
(`core/state.py`, `core/saved.py`, `shell/`).

Built on two changes in progress, assumed here:

- `Group.prepare`: one shared result per group node, passed to views as
  `context["shared"]`; assumed cached by group node and a hash of its resolved values.
- Layout templates: a template is data (CSS `grid-template-areas`); tiles are placed by
  area name. The exact field names follow that change.

Both features touch a blueprint rule, not a binding decision: §5.4 says "a page is a
top-level group" (feature 2), and §5.2 says a view sees only its own resolved values
(feature 8). D1 (sharing = groups, nearest wins, no `PageState`) holds in every
recommended option.

## Today, in short

| Item | How it works now | Where |
|---|---|---|
| page | a group node without a parent; path `/<page id>`; else the first page | `state.pages`, `page_of` |
| what a page draws | the page group, its descendants, and on the first page the loose tiles | `state.on_page`, `frame.main` |
| a tile's page | the root of its chain; one tile, one parent, one page | `state.chain` |
| navbar | the page group's controls | `frame` |
| link | `{"v": 1, "page": ..., "nodes": [...], "layout": ...}` | `saved.encode_link` |
| node keys read | `id`, `backend`, `view` or `group`, `parent`, `title`, `v`, `span`, `values`; any other node key is dropped; unknown keys inside `values` are kept | `saved._read_node` |
| a view's context | `node`, `span`, `width_px` (+ `shared` with `prepare`) | `state.run_node` |

Consequence: two pages that read the same group values are impossible today. Two
top-level groups hold two separate sets of values.

---

## Feature 2: several pages over the same state

### Problem

One backend wants "Overview", "Expert" and "Management": each a layout template and a
set of tiles, all reading the same group values (the scenario). Today page = root group,
so placement and sharing are the same thing. The feature separates them: groups say what
is shared, pages say what is drawn where.

### Options

**A. Pages as app data, outside the state.**
`build(..., pages=[Page(id, label, template, place={node_id: area})])`. The state keeps
groups and tiles as today; all tiles sit under the shared group. A page picks tiles by
node id (ids from the app's start state) and puts each in an area of its template.

**B. A page node in the state.**
A third node kind: `{"id": "p-1", "page": "<template>", "title": "Expert",
"place": {"<node id>": "<area>"}}`. Not part of any chain. Links and presets carry pages.

**C. A page attribute on tiles.**
`node["page"] = "expert"` (or a list), `node["area"] = "main"`. The pages and their
templates are declared by the app (`build(pages=...)`) or the backend. A tile on two
pages has one area for both.

Not considered further: page groups nested under the shared group (shared group → page
group → tiles). It needs no new field, but a tile on two pages becomes two nodes with
separate values, and `pages()` would need a marker anyway.

### Comparison

| | A. app data | B. page node | C. page attribute |
|---|---|---|---|
| state shape | unchanged | new node kind | two optional node keys |
| saved formats | unchanged; link `page` names a page id (still a string) | reader accepts page nodes: optional in v1 or new `v` (below) | reader keeps `page`, `area`: optional in v1 or new `v` |
| tile on two pages | yes, one node, an area per page | yes, an area per page | yes, but one area for all pages |
| pages editable at runtime | no (no add flow exists anyway, §8.2) | yes | partly (move a tile; pages fixed) |
| core functions | `pages`, `page_of`, `on_page`, `loose` take the page list; new `Page` dataclass and `check_pages` | the same, plus `index`, `is_group`, `chain` (skip pages), `start_state`, `read_state`, `_written`, `new_id` | `on_page`, `loose`, `pages` (from the declared list), `read_state` |
| shell | `build(pages=)`; page callback draws the page's template; nav from the list; navbar = groups of the page's tiles | as A, plus pages read from the state; a rename or add UI if wanted | as A |
| report | a tile's page = the first page that places it | as A | the tile's first page |
| cycles | none (pages are not in a chain) | a page may not place a page node; checked on read | none |
| validation | `check_pages`: unknown node ids, unknown areas, duplicate page ids, ids match `ID` | on read: limits (pages ≤ `MAX_NODES`, `place` entries ≤ nodes), unknown ids dropped with a note | unknown page or area: tile on the first page, with a note |
| effort | M (core S, shell S–M, tests) | L | M |
| reversal | cheap: drop `pages=`, the state never knew | costly: page nodes live in saved links and presets; a reader for them stays forever | medium: old links keep `page`/`area` keys; a later reader drops them |

### Saved-format question (B and C only)

`_read_node` drops unknown node keys, so an optional key is backward compatible (old
links read unchanged) but not forward compatible (a new link opened in an older build
loses the key without a note). CLAUDE.md says a format change needs a new `v`. For a
single local user forward compatibility hardly matters; the owner decides whether an
optional key counts as a change. A needs no answer.

### Rules that hold with A

- Without `pages=`, today's rule stays: pages are the top-level groups, loose tiles on
  the first.
- With `pages=`, those are the pages, in the order given; `/<page id>` and the link's
  `page` name them.
- The navbar shows the controls of every group in the chains of the page's tiles, each
  group node once, in reading order. A page whose tiles share one group shows that
  group, as now.
- `Group.prepare` runs per group node, not per page: switching pages recomputes nothing
  that is cached.
- Tile ids in the `Page` come from the start state (`build(start=...)`); a link that
  renames an id (`read_state` on a duplicate) leaves that tile unplaced, with a note.
- A tile placed on no page is drawn nowhere and listed in a note on the first page
  (owner question 3).

### Recommendation

**A, pages as app data.** It gives the consumer what it asked for (a template plus a
set of tiles per page, one set of group values) with no change to the saved formats, and
it keeps sharing (groups) and placement (pages) apart, as D1 intends.

Escape hatch: if users must add or rename pages at runtime, or a link must carry its
pages, move the same `Page` shape into the state as page nodes (option B), with a reader
for the new `v`. The `Page` fields and `check_pages` carry over; cost M.

### Questions for the owner (pages)

1. Pages fixed by the app (A), or editable at runtime and carried in links (B)?
2. May one tile node appear on two pages with the same values, or should each page get
   its own node (separate own values)?
3. A tile that no page places: hidden with a note, or shown on the first page as today's
   loose tiles?
4. Navbar: the controls of every group the page's tiles sit in, or groups named per
   page (`Page.groups`)?
5. For B or C only: may an optional node key be added under `v: 1`, or does it need
   `v: 2`?

---

## Feature 8: reference nodes (scenario A vs B)

### Problem

Every tile should be able to draw "scenario vs baseline" or "scenario A vs B". Today a
view gets only its own resolved values, so a comparison means duplicating controls in
the backend. The feature: a node names another node as its reference; the view gets
`context["reference"]`.

Proposed context entry, the same for every option that reaches the core:

```python
context["reference"] = None | {
    "node": "scen-2",          # the reference node's id
    "values": {...},           # resolved as if the tile sat under the reference node
    "shared": <prepare result of the reference node, or None>,
}
```

"Resolved as if the tile sat under the reference node": the reference node's chain,
then the tile's own values on top, coerced against the same controls. So a tile's own
settings (log scale, horizon it owns) apply to both curves (owner question 2).

### Options

**A. A `ref` field on nodes.**
`{"id": "scen-1", "group": "scenario", "ref": "scen-0", ...}`. Structural, like
`parent`. Inherited down the chain: the nearest node with a `ref` wins.

**B. The reference as a value: a control kind `ref` in a group ("reference group").**
The backend declares `Control("reference", kind="ref", label="Compare with")` in a
group. Its value is a node id or `""` (none), stored in `values` like any other key.
`run_node` reads the one `ref` value in force and fills `context["reference"]`.

**C. The comparison inside a view.**
No core change. The backend holds both parameter sets itself (e.g. a `compare_with`
select of named scenarios the backend owns, or keys `a_*`, `b_*`), and each view computes
both.

### Comparison

| | A. `ref` field | B. `ref` control value | C. inside the view |
|---|---|---|---|
| state shape | new optional node key | unchanged (a string in `values`) | unchanged |
| saved formats | reader keeps `ref`: optional in v1 or new `v` | unchanged; pinned links carry it as a value | unchanged |
| inheritance | new rule (nearest `ref` in the chain) | the existing one: group value, a tile may "Own" it | n/a |
| set from an event | no (`on_event` writes values only; would need E9-like return) | yes: `on_event` returns `{"reference": "scen-2"}` (the "Compare" button on an archetype card) | backend's own |
| core functions | `run_node`, `read_state`, `_written`, a `reference()` helper | `controls` (kind `ref`: coerce to `ID` or `""`), `check_backend` (at most one `ref` control per backend), `run_node`, a `reference()` helper | none |
| shell | a select in the node's settings, written as a node key (new write path) | the control drawn as a select whose options come from the state: group nodes of the same backend and group kind, other than the holder (display-only options, E5) | none |
| router | the `resolved` store also holds the reference's values and their hash, so a change in the reference re-runs the tile | same | none |
| cost per run | two resolves; reference `prepare` once per reference node (cached) | same | the view's own, twice |
| cycles | none if the reference's own `ref` is not followed (one level) | same | n/a |
| validation (in `run_node`, notes, never raises) | missing node, other backend, other group kind, a node in the tile's own chain (self) → `None` + note | same; plus `coerce` drops a malformed id | backend's own |
| generic for every backend | yes | yes | no; repeated per view |
| effort | M | M (core S–M, shell S) | S per backend, repeated |
| reversal | medium: links carry the key; a later reader drops it | cheap: drop the kind; old values become unknown keys, kept and never resolved (§5.4) | free |

Notes common to A and B:

- Allowed targets: group nodes of the same backend and group key as the node holding the
  reference, so the declared controls match. A tile as a target is refused (owner
  question 1).
- Ids renamed by `read_state` (a duplicate in a link) leave a dangling reference: `None`
  and a note, as for a dangling `parent` today.
- The reference node needs a place where its controls are edited. With pages (A above),
  a "Baseline" band or page drawing that group; without, a band per group node that has
  no tiles (owner question 5).
- `prepare` on the reference node: computed once per reference node and values hash,
  shared by every tile that points at it. This depends on the `prepare` cache being
  keyed by node and values, not by tile.

### Recommendation

**B, the reference as a value of a `ref` control declared by a group.** It reuses what
exists: values, inheritance, "Own", `on_event` write-back (the consumer's "Compare"
action), pinned links. The saved formats do not change. The core gains one control kind
and one context entry.

Escape hatch: if a node needs several references, or the reference must be structural
(set outside any group, by every backend without declaring a control), move to A. A
reader maps `values["reference"]` to the `ref` field once; cost S–M. If the generic
version proves unused, a backend can do C on its own at any time.

### Questions for the owner (references)

1. Which nodes may be references: only group nodes of the same backend and group key
   (recommended), or any node, tiles included?
2. Do the tile's own values (its view's controls and its "Own" keys) apply to the
   reference too (recommended), or does the reference use the reference node's values
   only?
3. One reference per node, or several (`context["references"]`, a list)?
4. May `on_event` write into the reference node (a drag on the baseline curve changes
   the baseline)? That is E9 (`{node_id: changes}`); not in the recommendation.
5. Where is a reference node with no tiles edited: a band with its controls on the page
   that uses it, or a page of its own?
6. Should a reference's own reference be followed? Recommended: no, one
   level only, which also rules out cycles.

---

## How the two fit together

- Pages decide placement, groups decide sharing, references decide comparison. None of
  the three changes how `resolve` merges a chain.
- A "Management" page can draw tiles of the scenario group with the baseline as
  reference; an "Expert" page the same group without one (a tile may "Own" the
  `reference` key and set it to `""`).
- Build order if both are accepted: pages (A) first, since it settles where a
  tile-less reference group is drawn; then references (B).

## Proposed decisions, if accepted

| # | Decision | Changes |
|---|---|---|
| D10 | pages are app data (`build(pages=...)`): a template and node ids placed in areas; without them, top-level groups as now | `core/state.py` page functions, a `Page` dataclass, `shell/app.py`, `shell/callbacks.py` (page, link), `shell/frame.py`, `report.py`; blueprint §5.4 and §6.1 |
| D11 | a reference is the value of a `ref` control declared by a group; views get `context["reference"]` (values and shared result), one level, same backend and group key | `core/controls.py`, `core/backend.py` (`check_backend`), `core/state.py` (`run_node`), router hash, the select's options from the state; blueprint §5.1, §5.2 |

## Owner decisions (2026-11-14)

- **D10, pages:** the app fixes the pages, `build(pages=[Page(id, label, template, place={node_id: area})])`;
  state and saved formats unchanged, the link's `page` names a page id; without `pages=`, pages
  stay the top-level groups. One tile node may be placed on several pages and shows the same
  values on each (one run serves both). Remaining questions take the note's recommendations.
- **D11, references:** only group nodes (same backend and group key) can be references, one
  level, no cycles, through a `ref` control kind declared by a group; views get
  `context["reference"] = {node, values, shared}` or None. The tile's own view settings and
  owned keys apply to the reference too, so A and B are drawn comparably; only the group values
  differ. Remaining questions take the note's recommendations.
- Order: pages first, then references.
