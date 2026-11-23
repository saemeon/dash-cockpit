// Scroll position -> continuous step position t, written to the store "t".
// t = i when the centre of step i is at the middle of the screen; linear in between.
// A dead zone around each step keeps the chart still while that step is read.
(function () {
  let last = -1;
  let pending = false;

  function position(steps) {
    const middle = window.innerHeight / 2;
    const centres = steps.map((s) => {
      const r = s.getBoundingClientRect();
      return r.top + r.height / 2;
    });
    if (middle <= centres[0]) return 0;
    for (let i = 0; i < centres.length - 1; i++) {
      if (middle < centres[i + 1]) {
        const f = (middle - centres[i]) / (centres[i + 1] - centres[i]);
        const g = Math.min(1, Math.max(0, (f - 0.2) / 0.6)); // dead zone at both ends
        return i + g * g * (3 - 2 * g); // smoothstep
      }
    }
    return centres.length - 1;
  }

  function update(steps) {
    pending = false;
    const t = Math.round(position(steps) * 500) / 500;
    if (t === last) return;
    last = t;
    steps.forEach((s, i) => s.classList.toggle("active", i === Math.round(t)));
    window.dash_clientside.set_props("t", { data: t });
  }

  function attach() {
    const steps = Array.from(document.querySelectorAll(".step"));
    if (!steps.length || !window.dash_clientside || !window.dash_clientside.set_props) return false;
    const schedule = () => {
      if (!pending) {
        pending = true;
        requestAnimationFrame(() => update(steps));
      }
    };
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    update(steps);
    return true;
  }

  const timer = setInterval(() => {
    if (attach()) clearInterval(timer);
  }, 200);
})();

// Blend two keyframes. Same structure: numbers and #rrggbb colours are interpolated.
// Different trace types or lengths: the later figure is drawn on, point by point.
(function () {
  const hex = (s) => typeof s === "string" && /^#[0-9a-f]{6}$/i.test(s);
  const rgb = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));
  const mix = (a, b, f) => {
    if (typeof a === "number" && typeof b === "number") return a + (b - a) * f;
    if (hex(a) && hex(b)) {
      const [x, y] = [rgb(a), rgb(b)];
      return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * f).toString(16).padStart(2, "0")).join("");
    }
    if (Array.isArray(a) && Array.isArray(b) && a.length === b.length) return a.map((v, i) => mix(v, b[i], f));
    if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a)) {
      const out = {};
      for (const k of Object.keys(b)) out[k] = k === "template" ? b[k] : k in a ? mix(a[k], b[k], f) : b[k];
      return out;
    }
    return f < 0.5 ? a : b;
  };
  const sameShape = (a, b) =>
    a.data.length === b.data.length &&
    a.data.every((t, i) => t.type === b.data[i].type && (t.x || []).length === (b.data[i].x || []).length);

  function drawOn(fig, f) {
    const data = fig.data.map((tr) => {
      const n = (tr.x || []).length;
      if (n < 2) return tr;
      const k = f * (n - 1);
      const j = Math.floor(k);
      const r = k - j;
      const x = tr.x.slice(0, j + 1);
      const y = tr.y.slice(0, j + 1);
      if (r > 0 && j + 1 < n) {
        x.push(tr.x[j] + (tr.x[j + 1] - tr.x[j]) * r);
        y.push(tr.y[j] + (tr.y[j + 1] - tr.y[j]) * r);
      }
      return { ...tr, x, y };
    });
    return { ...fig, data };
  }

  window.dash_clientside = window.dash_clientside || {};
  window.dash_clientside.story = {
    blend: function (t, frames) {
      const i = Math.min(Math.floor(t), frames.length - 1);
      const f = t - i;
      const a = frames[i];
      const b = frames[Math.min(i + 1, frames.length - 1)];
      let fig;
      if (f === 0 || a === b) fig = a;
      else if (sameShape(a, b)) fig = mix(a, b, f);
      else fig = drawOn(b, f);
      return [fig, "t = " + t.toFixed(3)];
    },
  };
})();
