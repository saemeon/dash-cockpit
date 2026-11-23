// dash-cockpit stories: one script for the HTML file and the Dash page.
//
// A story root (.ck-story) holds text steps (.ck-story-step), a stage with one panel per
// step (.ck-story-panel) and a morph chart (.ck-story-morph), a stepper bar
// (.ck-story-nav) and the keyframes as JSON (.ck-story-frames). Its data-mode is one of
// swap, morph, snap, stepper; a .ck-story-mode select switches it.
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

  // ------------------------------------------------------------ one story
  function story(root) {
    const steps = Array.from(root.querySelectorAll(".ck-story-step"));
    const panels = Array.from(root.querySelectorAll(".ck-story-panel"));
    const dots = Array.from(root.querySelectorAll(".ck-story-dot"));
    const morph = root.querySelector(".ck-story-morph");
    const framesNode = root.querySelector(".ck-story-frames");
    const frames = framesNode ? JSON.parse(framesNode.textContent || "[]") : [];
    const figuresNode = root.querySelector(".ck-story-figures"); // HTML file only
    const figures = figuresNode ? JSON.parse(figuresNode.textContent || "[]") : null;
    let current = -1;
    let lastT = -1;
    let pending = false;

    const mode = () => root.dataset.mode;
    const scrolls = () => mode() !== "stepper";

    function drawFigures() {
      // HTML file: draw each panel's figures once (the Dash page has dcc.Graph).
      if (!figures || !window.Plotly) return;
      root.querySelectorAll(".ck-story-figure[data-figure]").forEach((el) => {
        if (el.dataset.drawn) return;
        const f = figures[Number(el.dataset.figure)];
        window.Plotly.newPlot(el, f.data || [], f.layout || {}, CONFIG);
        el.dataset.drawn = "1";
      });
    }

    function drawMorph(t) {
      if (!morph || !window.Plotly || !frames.length) return;
      const fig = blend(frames, t);
      if (fig) window.Plotly.react(morph, fig.data || [], fig.layout || {}, CONFIG);
    }

    function show(i, by) {
      i = Math.max(0, Math.min(steps.length - 1, i));
      if (i !== current) {
        current = i;
        steps.forEach((s, k) => s.classList.toggle("active", k === i));
        panels.forEach((p, k) => p.classList.toggle("active", k === i));
        dots.forEach((d, k) => d.classList.toggle("active", k === i));
        const back = root.querySelector(".ck-story-back");
        const next = root.querySelector(".ck-story-next");
        if (back) back.disabled = i === 0;
        if (next) next.disabled = i === steps.length - 1;
        if (steps[i].id) history.replaceState(null, "", "#" + steps[i].id);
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

    function setMode(m) {
      root.dataset.mode = m;
      document.documentElement.classList.toggle("ck-story-snapping", m === "snap");
      const select = root.querySelector(".ck-story-mode");
      if (select) select.value = m;
      lastT = -1;
      if (m === "morph") drawMorph(Math.max(current, 0));
      const keep = current;
      current = -1;
      if (scrolls() && keep >= 0) {
        show(keep, "mode");
        steps[keep].scrollIntoView({ block: "center" });
      } else show(Math.max(keep, 0), "mode");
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
      if (e.target.classList && e.target.classList.contains("ck-story-mode")) setMode(e.target.value);
    });
    document.addEventListener("keydown", (e) => {
      if (mode() !== "stepper" || (e.target.closest && e.target.closest("input, textarea, select"))) return;
      const by = { ArrowRight: 1, ArrowDown: 1, PageDown: 1, ArrowLeft: -1, ArrowUp: -1, PageUp: -1 }[e.key];
      if (by) {
        e.preventDefault();
        show(current + by, "key");
      }
    });

    // start: the step in the address, else the first
    drawFigures();
    const start = location.hash ? steps.findIndex((s) => "#" + s.id === location.hash) : -1;
    setMode(mode());
    if (start >= 0) {
      if (scrolls()) steps[start].scrollIntoView({ block: "center" });
      show(start, "start");
    } else if (scrolls()) pick();
    else show(0, "start");
    // plotly.js may load after this script (Dash loads it with the first graph)
    if (!window.Plotly) {
      const wait = setInterval(() => {
        if (!window.Plotly) return;
        clearInterval(wait);
        drawFigures();
        if (mode() === "morph") drawMorph(lastT >= 0 ? lastT : Math.max(current, 0));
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
