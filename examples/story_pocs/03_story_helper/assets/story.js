// Generic: every .story element gets one Scrollama instance; its step index goes to the
// store named in data-store. Scrollama fires on entering a step at the screen middle.
(function () {
  const done = new WeakSet();

  function attach() {
    if (!window.scrollama || !window.dash_clientside || !window.dash_clientside.set_props) return;
    document.querySelectorAll(".story").forEach((root) => {
      if (done.has(root)) return;
      done.add(root);
      const store = root.dataset.store;
      const steps = root.querySelectorAll(".story-step");
      scrollama()
        .setup({ step: steps, offset: 0.5 })
        .onStepEnter(({ element, index }) => {
          steps.forEach((s) => s.classList.toggle("active", s === element));
          window.dash_clientside.set_props(store, { data: index });
        });
    });
  }

  // Stories may be drawn later (pages, tabs): look for new ones as the page changes.
  new MutationObserver(attach).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("load", attach);
  window.addEventListener("resize", () => window.dispatchEvent(new Event("scroll")));
})();
