// The baseline's watcher plus the URL hash: the active step is written to "step" and to
// #step-N (replaceState, so scrolling does not fill the history); on load, a hash scrolls there.
(function () {
  let current = -1;
  let pending = false;

  function update(steps) {
    pending = false;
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
    if (best === current) return;
    current = best;
    steps.forEach((s, i) => s.classList.toggle("active", i === best));
    history.replaceState(null, "", "#step-" + (best + 1));
    window.dash_clientside.set_props("step", { data: best });
  }

  function attach() {
    const steps = Array.from(document.querySelectorAll(".step"));
    if (!steps.length || !window.dash_clientside || !window.dash_clientside.set_props) return false;
    const target = location.hash && document.getElementById(location.hash.slice(1));
    if (target) target.scrollIntoView({ block: "center" });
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

  // "Link to this step": centre the step instead of the browser's jump to its top.
  document.addEventListener("click", (e) => {
    const a = e.target.closest('a[href^="#step-"]');
    if (!a) return;
    e.preventDefault();
    navigator.clipboard?.writeText(location.origin + location.pathname + a.getAttribute("href")).catch(() => {});
    document.getElementById(a.getAttribute("href").slice(1)).scrollIntoView({ block: "center", behavior: "smooth" });
  });
})();
