// Watch the text steps; the step whose centre is nearest the middle of the screen is active.
// Writes its index into the "step" store with dash_clientside.set_props, only when it changes.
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
    window.dash_clientside.set_props("step", { data: best });
  }

  function attach() {
    const steps = Array.from(document.querySelectorAll(".step"));
    if (!steps.length || !window.dash_clientside || !window.dash_clientside.set_props) {
      return false;
    }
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
