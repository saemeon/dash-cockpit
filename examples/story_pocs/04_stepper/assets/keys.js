// Back/Next buttons and arrow keys move the stepper. The step is counted here, not from
// n_clicks: fast presses (a held key) would otherwise be merged and lost.
(function () {
  function move(by) {
    const last = document.querySelectorAll(".mantine-Stepper-step").length - 1;
    const from = window.storyActive ?? 0;
    window.storyActive = Math.max(0, Math.min(last, from + by));
    window.dash_clientside.set_props("stepper", { active: window.storyActive });
  }

  document.addEventListener("click", (e) => {
    const button = e.target.closest?.("#back, #next");
    if (button) move(button.id === "next" ? 1 : -1);
    const label = e.target.closest?.(".mantine-Stepper-step"); // dmc moves there itself
    if (label) window.storyActive = [...label.parentNode.querySelectorAll(".mantine-Stepper-step")].indexOf(label);
  });

  document.addEventListener("keydown", (e) => {
    if (e.target.closest?.("input, textarea, select")) return;
    const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (by) {
      e.preventDefault();
      move(by);
    }
  });
})();
