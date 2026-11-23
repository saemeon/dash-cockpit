# Scrollytelling in Dash: proofs of concept

Eight small apps that show a data story: as the reader moves through text steps, the
chart changes. All use the same synthetic story (oil in Swiss final demand: origins as
bars, then the total over time with 2020 marked), so they compare directly.

Run one from its folder (04 needs `--with dash-mantine-components`; the others ignore it):

```bash
uv run --no-project --with dash --with plotly --with dash-mantine-components python app.py
```

| Folder | Port | Idea |
|---|---|---|
| `00_baseline` | 8050 | Sticky chart, text steps, JS picks the step nearest the screen centre, clientside callback swaps a precomputed figure. |
| `01_css_snap` | 8051 | No JS, no callback: full-screen sections that snap (CSS scroll-snap), each with its own chart; CSS scroll-driven animation fades them in. |
| `02_progress_morph` | 8052 | Scroll position becomes a real number t; the chart blends the two nearest keyframes (bars grow and change colour, the line is drawn year by year). |
| `03_story_helper` | 8053 | A pure-Python `story(app, name, steps)` helper on Scrollama; two stories in one article, no per-story JS. |
| `04_stepper` | 8054 | No scrolling: dmc Stepper with Back/Next and arrow keys, like slides. |
| `05_cockpit_presets` | 8055 | A step holds control values, not a figure; the server runs a mock `run(values, context)`; the URL hash follows the step; each step opens in an editable cockpit (`/cockpit?s=`). |
| `06_story_core` | 8056 | A story core with no Dash: `Step` and `to_html(steps, path, plotly="cdn" \| "inline")` write one self-contained HTML file. Two thin adapters: a report recipe (reportbuilder element dicts) → steps → HTML, and a Dash page that serves the core's JS and CSS as its assets. Step detection is the hybrid: an IntersectionObserver on a thin middle band only triggers; the step nearest the centre is computed. |
| `07_all_modes` | 8057, 8058 | The draft subpackage `dash_cockpit.story`: one story, all modes (swap, morph, snap, stepper) with a switch, steps as figures or cockpit tiles, a cockpit on 8058 that each tile step links to, and the same story as `story.html`. Run with `uv run python app.py` (needs the repository's environment). |

## Comparison

Lines of JS: non-blank, non-comment lines in `assets/*.js`.

| | Lines of JS | Smoothness | Robust when jumping | Effort as a dash-cockpit story page | What breaks or is missing |
|---|---|---|---|---|---|
| 00 baseline | 41 | Discrete swap with a short CSS fade. | Yes: the step is computed from positions, not from events. | Low: the JS is generic; figures would come from presets (see 05). | A precomputed figure per step: fine for a few steps, heavy for many large figures. |
| 01 CSS snap | 0 | Fade-in per section; no change inside one chart. | Yes: nothing to get out of sync. | Very low, but it is not one chart that changes: closer to a slide deck that scrolls. | Snap is forced (mandatory): long text in a step is cut. `animation-timeline` works in the pane's Chromium; other browsers not checked (without it there is no fade, nothing else breaks). A chart per step costs memory with many steps. |
| 02 progress morph | 97 | Best: continuous, follows the scroll in both directions, stops when the scroll stops. | Yes: every t gives one complete figure; no Plotly transition can be cut. | Medium: keyframes must have the same structure to morph (same traces, lengths, fixed axis ranges); the blend rules (morph vs draw-on) are a small contract. | Only numbers and `#rrggbb` colours blend; titles switch at halfway. A Plotly.react per animation frame: fine for small figures, untested for big ones. |
| 03 story helper (Scrollama) | 21 + Scrollama (CDN) | Like the baseline. | Yes in my tests, including jumps across both stories. Scrollama uses IntersectionObserver, which the baseline found less reliable; it held here. | Low: this is the shape of the API (`story(app, name, steps)`). | Depends on a CDN script (vendor it for offline use). Stories drawn later need the MutationObserver in `story.js`. |
| 04 stepper | 22 | Discrete, deliberate. | Yes, after a fix (below). | Low: a step index and a figure per step. | Not scrollytelling: the reader clicks. Good for talks and for mobile. |
| 05 cockpit presets | 49 (the baseline's watcher plus the hash) | Discrete; a step waits for the server (`dcc.Loading` after 0.4 s). | Yes: fast jumps with a 0.3 s server delay end on the right figure (Dash drops stale responses). | This is the plug-in: steps are presets, the backend's `run` draws them, links are the cockpit's link tokens. | A server round trip per step change; no precomputation. The hash is replaced, not pushed, so Back does not walk through steps (on purpose). |
| 06 story core | 70 (one script for both the HTML file and Dash) | Like the baseline. | Yes: jumps in mixed order passed in the HTML file and in Dash; the IntersectionObserver only triggers, the step comes from positions. | Low: the cockpit story page becomes an adapter that turns presets into steps (with 05's `run`). | The HTML file is static: its figures are fixed at export, no server and no controls. `inline` is 4.7 MB because of plotly.js. |
| 07 all modes | 223 (`src/dash_cockpit/story/static/story.js`) | Each mode as in its POC; the switch keeps the active step. | Yes: jumps in mixed order in swap, snap and the HTML file; morph and stepper checked at set positions. | Done: this is the draft. | Every step is drawn once, when the page or file is made (no live controls). Morph uses each step's first figure; a step without one keeps the last. |

## What I checked (browser pane, Dash 4.5.0, plotly 7.1.0, dmc 3.0.0)

For every POC: jumped between steps in mixed order (for example 4, 1, 5, 2, 3) with
`scrollIntoView`, then read the active step and the chart's title and trace type from
the page. All matched. The console showed no errors from the final versions.

- 01: each section snaps to top 0 after a jump; no horizontal overflow (fixed: the
  charts overflowed until `.chart` got `min-width: 0`).
- 02: at t = 1.5 the two highlighted bars are half-way in colour (`#c6866d`); at
  t = 3.66 the line is drawn to 2021 (7 of 9 points, the last one interpolated).
- 03: jumps inside and across the two stories; each chart shows its own active step.
- 04: Next, Back, arrow keys, clicks on step labels, and three or six fast presses.
  **Bug found and fixed:** fast presses were lost (three presses moved one step),
  because several clicks in one tick give the same `n_clicks`. The step is now counted
  in `keys.js` and written with `set_props`.
- 05: loading `/#step-4` opens at step 4; the hash follows the step; rapid jumps
  5 → 1 → 4 end on step 4; "Open in cockpit" for step 3 shows the three highlighted
  regions; a garbage token gives the defaults. `read_token` was checked with six bad
  tokens (wrong types, unknown regions, wrong `v`): none raised.

- 06: `python app.py` wrote `story_cdn.html` (50 KB; loads plotly.js 4.1.1 from
  cdn.plot.ly) and `story_inline.html` (4,752 KB). The browser pane cannot open
  `file://`, so: (1) headless Chrome opened both as `file://` and drew the first step's
  chart; (2) the pane loaded both from a plain static server (no Python backend) and
  passed jumps 4, 1, 5, 3, 2, 5, 1; (3) the Dash page (8056) passed the same jumps.
  The core imports no Dash (checked: `dash` not in `sys.modules` after the import). The
  recipe adapter gives 5 steps from 17 elements, joins two paragraphs, skips the page
  break and unknown types.
- Hover after swaps (open question from the research notes): after several step
  changes, a real mouse hover over the Norway bar showed "(31, Norway)", both with
  `Plotly.react` in the HTML file and with `dcc.Graph` in Dash. One sticky chart per
  story, so the closeread issue (#190, several sticky Plotly charts) was not tested.

Not checked: real wheel and touch scrolling by a person (the pane was hidden, so I
could not judge smoothness by eye), mobile layouts, Firefox and Safari, large figures.
These need the owner.

## Decision (owner, 2026-11-23) and the draft

The owner chose a subpackage of dash-cockpit, `dash_cockpit.story`, with a Dash-free
core and HTML export and a Dash app; a step shows a figure or a cockpit tile; no saved
story format yet. That is built (07 runs it). Checked for 07 in the browser pane:
jumps in mixed order (swap: 18 of 18 after a reload; one miss on the very first load
did not repeat, likely the hidden pane holding back animation frames, so the script now
also checks on a timer), a deep link (`#covid`) opens step 7, morph blends at 0.5
between steps (bars at half length, colours half-way), the table step keeps the last
figure, snap sets the page to snap and each step to the screen height, the stepper
clamps fast arrow presses and Back, the switch keeps the active step, hover works on
the active panel, and a tile step's link opens the cockpit at that step's state. The
HTML file: CDN 119 KB, inline 4.9 MB; both drawn as `file://` in headless Chrome, and
every mode checked in the pane through a static server.

## Recommendation (before the decision)

Build an isolated story core (**06**) whose Dash adapter turns cockpit presets into steps (**05**), with **02** as an option:

1. Steps are cockpit states (05). That gives reproducible, linkable steps for free, uses
   the frozen `run(values, context)` contract, and makes the story the interactive twin
   of a report (a recipe is already a list of pinned states).
2. Keep the baseline's rule (00): the active step is the one nearest the screen centre,
   computed from positions. 06 triggers it with an IntersectionObserver instead of every
   scroll event; both are robust when jumping, and neither needs a library.
   Precompute the step figures at build time when the backend is slow, so scrolling
   does not wait on the server; fall back to a server run when a step has no cache.
3. Offer the progress morph (02) per step pair, where two consecutive presets give
   figures of the same structure (same view, other highlight or year): the blend then
   comes for free. Where they differ, keep the swap or the draw-on.
4. API in the shape of 03: `story(steps)` in Python, where a step is a title, a text
   and a preset. The JS stays generic.

5. Build the story as an isolated core (06), with adapters on top: the HTML export
   (for reportbuilder) and the Dash page (for the cockpit). The scroll script and CSS
   are written once and serve both. Use 06's hybrid step detection (IntersectionObserver
   triggers, positions decide); it passed the same jump tests as the baseline's scroll
   handler. Keep inlined Scrollama (03) as the fallback if edge cases appear.

**Where the core should live: its own small package**, not a module of
dash-reportbuilder. Reasons: (a) it has two consumers, reportbuilder (export) and
dash-cockpit (story page); as a reportbuilder module, the cockpit's story page would
need reportbuilder installed (today only the optional `report` extra). (b) It imports no
Dash and needs plotly only to write plotly.js, so it is a natural standard-library
package with JS and CSS as package data. (c) Its CSS should take the brand's tokens,
which fits the brand family. Cost: one more repo (template, CI, release). If that cost
is too high now, start it as `dash_reportbuilder.story` with no Dash import inside, and
move it out when the cockpit needs it.

Existing tools (from a web search, not checked by me): no Python
package or Dash component for scrollytelling exists; Quarto closeread needs the Quarto
CLI and gives no live Dash page; Scrollama is small and MIT and can be inlined.

Drop 01 for the story page (it is a scrolling slide deck), but keep the idea for a
"print/export" view. Keep 04's stepper as a second mode of the same story (talks,
mobile), since it reads the same steps.
