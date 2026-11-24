// dash-cockpit stories: one script for the HTML file and the Dash page.
//
// A story root (.ck-story) holds text steps (.ck-story-step), a stage with one panel per
// step (.ck-story-panel) and a morph chart (.ck-story-morph), and a stepper bar
// (.ck-story-nav). Its data-mode is one of swap, morph, snap, stepper; a .ck-story-mode
// select switches it. In the HTML file each figure is a .ck-story-figure with its JSON in
// its own .ck-story-figure-data; in the Dash page, dcc.Graph draws the figures. Morph
// takes each step's first figure.
//
// The active step is the one whose centre is nearest the middle of the screen. An
// IntersectionObserver on a thin middle band triggers the check (robust when the reader
// jumps); morph also listens to scroll, since it follows the position between steps.
(function () {
  "use strict";
  const seen = new WeakSet();
  const CONFIG = { responsive: true, displayModeBar: false };

  // ------------------------------------------------------------ blending (morph)
  const isHex = (s) => typeof s === "string" && /^#[0-9a-f]{6}$/i.test(s);
  const rgb = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));
  function mix(a, b, f) {
    if (typeof a === "number" && typeof b === "number") return a + (b - a) * f;
    if (isHex(a) && isHex(b)) {
      const x = rgb(a);
      const y = rgb(b);
      return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * f).toString(16).padStart(2, "0")).join("");
    }
    if (Array.isArray(a) && Array.isArray(b) && a.length === b.length) return a.map((v, i) => mix(v, b[i], f));
    if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a) && !Array.isArray(b)) {
      const out = {};
      for (const k of Object.keys(b)) out[k] = k === "template" ? b[k] : k in a ? mix(a[k], b[k], f) : b[k];
      return out;
    }
    return f < 0.5 ? a : b;
  }
  const traces = (fig) => fig.data || [];
  function sameShape(a, b) {
    const x = traces(a);
    const y = traces(b);
    return x.length === y.length && x.every((t, i) => t.type === y[i].type && (t.x || []).length === (y[i].x || []).length);
  }
  function drawOn(fig, f) {
    const data = traces(fig).map((tr) => {
      const n = Array.isArray(tr.x) ? tr.x.length : 0;
      if (n < 2 || !Array.isArray(tr.y) || typeof tr.x[0] !== "number") return tr;
      const k = f * (n - 1);
      const j = Math.floor(k);
      const r = k - j;
      const x = tr.x.slice(0, j + 1);
      const y = tr.y.slice(0, j + 1);
      if (r > 0 && j + 1 < n) {
        x.push(tr.x[j] + (tr.x[j + 1] - tr.x[j]) * r);
        y.push(tr.y[j] + (tr.y[j + 1] - tr.y[j]) * r);
      }
      return Object.assign({}, tr, { x: x, y: y });
    });
    return Object.assign({}, fig, { data: data });
  }
  // The figure at position t (2.5: half-way from step 3 to step 4). Steps without a
  // figure keep the one before.
  function blend(frames, t) {
    const filled = [];
    let last = null;
    frames.forEach((f) => {
      last = f || last;
      filled.push(last);
    });
    const i = Math.min(Math.floor(t), filled.length - 1);
    const f = t - i;
    const a = filled[i];
    const b = filled[Math.min(i + 1, filled.length - 1)];
    if (!a || !b) return a || b;
    if (f === 0 || a === b) return a;
    return sameShape(a, b) ? mix(a, b, f) : drawOn(b, f);
  }

  // ------------------------------------------------------------ positions
  function centres(steps) {
    return steps.map((s) => {
      const r = s.getBoundingClientRect();
      return r.top + r.height / 2;
    });
  }
  function nearest(steps) {
    const middle = window.innerHeight / 2;
    let best = 0;
    let distance = Infinity;
    centres(steps).forEach((c, i) => {
      if (Math.abs(c - middle) < distance) {
        distance = Math.abs(c - middle);
        best = i;
      }
    });
    return best;
  }
  // Continuous position: i when step i's centre is at the middle, with a still zone
  // around each step so the chart rests while it is read.
  function position(steps) {
    const middle = window.innerHeight / 2;
    const c = centres(steps);
    if (middle <= c[0]) return 0;
    for (let i = 0; i < c.length - 1; i++) {
      if (middle < c[i + 1]) {
        const f = (middle - c[i]) / (c[i + 1] - c[i]);
        const g = Math.min(1, Math.max(0, (f - 0.2) / 0.6));
        return i + g * g * (3 - 2 * g);
      }
    }
    return c.length - 1;
  }

  // ------------------------------------------------------------ the page
  const WAIT_LIMIT = 15000; // ms to wait for plotly.js before saying it did not load
  const snapping = new Set(); // the stories in snap mode
  function updateSnapping() {
    const html = document.documentElement;
    html.classList.toggle("ck-story-snapping", snapping.size > 0);
    // with several stories, mandatory snapping would trap the reader in one of them
    html.classList.toggle("ck-story-snapping-soft", document.querySelectorAll(".ck-story").length > 1);
  }
  function inView(root) {
    const r = root.getBoundingClientRect();
    const middle = window.innerHeight / 2;
    return r.top <= middle && r.bottom >= middle;
  }
  function note(el, text) {
    const p = document.createElement("p");
    p.className = "ck-story-note";
    p.textContent = text;
    el.replaceChildren(p);
  }
  function clone(obj) {
    try {
      return structuredClone(obj);
    } catch (e) {
      return null;
    }
  }

  // ------------------------------------------------------------ one story
  function story(root) {
    const steps = Array.from(root.querySelectorAll(".ck-story-step"));
    const panels = Array.from(root.querySelectorAll(".ck-story-panel"));
    const dots = Array.from(root.querySelectorAll(".ck-story-dot"));
    const morph = root.querySelector(".ck-story-morph");
    const parsed = new Map(); // figure index -> figure, or null when it cannot be read
    let frames = null; // per step: its first figure, or null
    let current = -1;
    let lastT = -1;
    let pending = false;

    const mode = () => root.dataset.mode;
    const scrolls = () => mode() !== "stepper";

    function figureData(k) {
      if (!parsed.has(k)) {
        const el = root.querySelector('.ck-story-figure-data[data-figure="' + k + '"]');
        let fig = null;
        try {
          fig = el ? JSON.parse(el.textContent) : null;
        } catch (e) {
          fig = null;
        }
        parsed.set(k, fig);
      }
      return parsed.get(k);
    }

    // HTML file: draw a panel's figures; one that cannot be read or drawn shows a note.
    function drawPanel(i) {
      if (!window.Plotly || !panels[i]) return;
      panels[i].querySelectorAll(".ck-story-figure[data-figure]").forEach((el) => {
        if (el.dataset.drawn) return;
        const fig = figureData(el.dataset.figure);
        const failed = () => {
          el.dataset.drawn = "failed";
          note(el, "This chart could not be drawn.");
        };
        if (!fig) return failed();
        try {
          el.dataset.drawn = "1";
          Promise.resolve(window.Plotly.newPlot(el, fig.data || [], fig.layout || {}, CONFIG)).catch(failed);
        } catch (e) {
          failed();
        }
      });
    }
    const drawNear = (i) => [i - 1, i, i + 1].forEach(drawPanel);

    // A step's figure for morph: the HTML file's JSON, or the Dash page's drawn chart.
    function frameOf(panel) {
      const own = panel.querySelector(".ck-story-figure[data-figure]");
      if (own) return figureData(own.dataset.figure);
      const gd = panel.querySelector(".js-plotly-plot");
      return gd && gd.data ? clone({ data: gd.data, layout: gd.layout }) : null;
    }
    function getFrames() {
      if (frames) return frames;
      const found = panels.map(frameOf);
      const waiting = panels.some((p, i) => !found[i] && p.querySelector(".dash-graph"));
      if (!waiting) frames = found; // the Dash page: keep only once every chart is drawn
      return found;
    }

    function drawMorph(t) {
      if (!morph || !window.Plotly) return;
      const fig = blend(getFrames(), t);
      if (!fig) return;
      try {
        window.Plotly.react(morph, fig.data || [], fig.layout || {}, CONFIG);
      } catch (e) {
        note(morph, "This chart could not be drawn.");
      }
    }

    function show(i, by) {
      i = Math.max(0, Math.min(steps.length - 1, i));
      drawNear(i);
      if (i !== current) {
        current = i;
        steps.forEach((s, k) => s.classList.toggle("active", k === i));
        panels.forEach((p, k) => p.classList.toggle("active", k === i));
        dots.forEach((d, k) => d.classList.toggle("active", k === i));
        const back = root.querySelector(".ck-story-back");
        const next = root.querySelector(".ck-story-next");
        if (back) back.disabled = i === 0;
        if (next) next.disabled = i === steps.length - 1;
        // only the story being read writes the address
        if (steps[i].id && by !== "start" && inView(root)) {
          history.replaceState(null, "", "#" + steps[i].id);
        }
      }
      if (mode() === "morph" && by !== "scroll") drawMorph(i);
    }

    function pick() {
      pending = false;
      if (!scrolls()) return;
      show(nearest(steps), "scroll");
      if (mode() === "morph") {
        const t = Math.round(position(steps) * 500) / 500;
        if (t !== lastT) {
          lastT = t;
          drawMorph(t);
        }
      }
    }
    // One check per frame; a timer as well, since a hidden or busy page may hold back
    // animation frames (pick returns at once when it has already run).
    const schedule = () => {
      if (!pending) {
        pending = true;
        requestAnimationFrame(() => pending && pick());
        setTimeout(() => pending && pick(), 150);
      }
    };

    function setMode(m, scroll) {
      root.dataset.mode = m;
      if (m === "snap") snapping.add(root);
      else snapping.delete(root);
      updateSnapping();
      const select = root.querySelector(".ck-story-mode");
      if (select) select.value = m;
      lastT = -1;
      if (m === "morph") drawMorph(Math.max(current, 0));
      const keep = current;
      current = -1;
      if (scroll && scrolls() && keep >= 0) steps[keep].scrollIntoView({ block: "center" });
      show(Math.max(keep, 0), scroll ? "mode" : "start");
      window.dispatchEvent(new Event("resize")); // let Plotly fit charts that were hidden
    }

    // events
    const band = new IntersectionObserver(schedule, { rootMargin: "-45% 0px -45% 0px" });
    steps.forEach((s) => band.observe(s));
    window.addEventListener("scroll", () => {
      if (mode() === "morph") schedule();
    }, { passive: true });
    window.addEventListener("resize", schedule);
    root.addEventListener("click", (e) => {
      const target = e.target.closest ? e.target : null;
      if (!target) return;
      if (target.closest(".ck-story-back")) show(current - 1, "button");
      else if (target.closest(".ck-story-next")) show(current + 1, "button");
      else if (target.closest(".ck-story-dot")) {
        const k = dots.indexOf(target.closest(".ck-story-dot"));
        if (scrolls()) steps[k].scrollIntoView({ block: "center", behavior: "smooth" });
        else show(k, "button");
      }
    });
    root.addEventListener("change", (e) => {
      if (e.target.classList && e.target.classList.contains("ck-story-mode")) setMode(e.target.value, true);
    });
    // Keys move this story only when it has the focus, or nothing has it and the story
    // is in the middle of the screen.
    document.addEventListener("keydown", (e) => {
      if (mode() !== "stepper" || (e.target.closest && e.target.closest("input, textarea, select"))) return;
      const focus = document.activeElement;
      const free = !focus || focus === document.body || focus === document.documentElement;
      if (!(root.contains(focus) || (free && inView(root)))) return;
      const by = { ArrowRight: 1, ArrowDown: 1, PageDown: 1, ArrowLeft: -1, ArrowUp: -1, PageUp: -1 }[e.key];
      if (by) {
        e.preventDefault();
        show(current + by, "key");
      }
    });

    // start: the step in the address, else the first
    const start = location.hash ? steps.findIndex((s) => "#" + s.id === location.hash) : -1;
    setMode(mode(), false);
    if (start >= 0) {
      if (scrolls()) steps[start].scrollIntoView({ block: "center" });
      show(start, "start");
    } else if (scrolls()) pick();
    else show(0, "start");
    // plotly.js may load after this script (Dash loads it with the first graph); a page
    // whose plotly.js does not come (offline, CDN blocked) says so after a while.
    if (!window.Plotly) {
      const since = Date.now();
      const wait = setInterval(() => {
        if (window.Plotly) {
          clearInterval(wait);
          drawNear(Math.max(current, 0));
          if (mode() === "morph") drawMorph(lastT >= 0 ? lastT : Math.max(current, 0));
        } else if (Date.now() - since > WAIT_LIMIT) {
          clearInterval(wait);
          const stage = root.querySelector(".ck-story-stage");
          const message = document.createElement("p");
          message.className = "ck-story-message";
          message.textContent =
            "The charts cannot be shown: plotly.js did not load (offline, or its address is blocked).";
          if (stage) stage.prepend(message);
        }
      }, 100);
    }
  }

  function scan() {
    document.querySelectorAll(".ck-story").forEach((root) => {
      if (seen.has(root)) return;
      seen.add(root);
      story(root);
    });
  }
  // A Dash page draws the story after load: look again when the page changes.
  new MutationObserver(scan).observe(document.documentElement, { childList: true, subtree: true });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", scan);
  else scan();
})();
