// Story scroll script, shared by the HTML export and the Dash page.
// Step detection is a hybrid: an IntersectionObserver on a thin band at the screen middle
// only *triggers*; the active step is then computed as the step whose centre is nearest
// the middle (robust when the reader jumps). A change of step goes to a handler:
//   data-mode="static": draw the step's figure with Plotly.react (figures in the page);
//   data-store="<id>":  write the index to that Dash store with dash_clientside.set_props.
(function () {
  const seen = new WeakSet();

  function nearest(steps) {
    const middle = window.innerHeight / 2;
    let best = 0;
    let bestDistance = Infinity;
    steps.forEach((s, i) => {
      const r = s.getBoundingClientRect();
      const d = Math.abs(r.top + r.height / 2 - middle);
      if (d < bestDistance) {
        bestDistance = d;
        best = i;
      }
    });
    return best;
  }

  function staticHandler(root) {
    const figures = JSON.parse(root.querySelector(".story-figures").textContent);
    const chart = root.querySelector(".story-chart");
    const config = { responsive: true, displayModeBar: false };
    return (i) => {
      const f = figures[i];
      window.Plotly.react(chart, f.data, f.layout, config);
    };
  }

  function dashHandler(root) {
    const store = root.dataset.store;
    return (i) => window.dash_clientside.set_props(store, { data: i });
  }

  function watch(root) {
    const steps = Array.from(root.querySelectorAll(".story-step"));
    if (!steps.length) return;
    const onStep = root.dataset.store ? dashHandler(root) : staticHandler(root);
    let current = -1;
    let pending = false;
    const pick = () => {
      pending = false;
      const best = nearest(steps);
      if (best === current) return;
      current = best;
      steps.forEach((s, i) => s.classList.toggle("active", i === best));
      onStep(best);
    };
    const schedule = () => {
      if (!pending) {
        pending = true;
        requestAnimationFrame(pick);
      }
    };
    const band = new IntersectionObserver(schedule, { rootMargin: "-45% 0px -45% 0px" });
    steps.forEach((s) => band.observe(s));
    window.addEventListener("resize", schedule);
    pick();
  }

  function ready(root) {
    if (root.dataset.store) return !!(window.dash_clientside && window.dash_clientside.set_props);
    return !!window.Plotly;
  }

  function scan() {
    document.querySelectorAll(".story").forEach((root) => {
      if (seen.has(root) || !ready(root)) return;
      seen.add(root);
      watch(root);
    });
  }

  // A Dash page draws its stories after load: look again whenever the page changes.
  new MutationObserver(scan).observe(document.documentElement, { childList: true, subtree: true });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", scan);
  else scan();
  window.addEventListener("load", scan);
})();
