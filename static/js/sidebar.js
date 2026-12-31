(() => {
  const toggle = document.getElementById("sidebar-toggle");
  const mobile = window.matchMedia("(max-width: 860px)");
  const key = "atlas.sidebar.collapsed";
  let collapsed = false;
  let mobileOpen = false;

  try {
    collapsed = localStorage.getItem(key) === "true";
  } catch {
    // Storage may be disabled.
  }

  function render() {
    const expanded = mobile.matches ? mobileOpen : !collapsed;
    document.body.classList.toggle("sidebar-collapsed", !expanded);
    toggle.setAttribute("aria-expanded", String(expanded));
    toggle.title = expanded ? "Recolher menu" : "Expandir menu";
    toggle.setAttribute("aria-label", toggle.title);
  }

  toggle.addEventListener("click", () => {
    if (mobile.matches) {
      mobileOpen = !mobileOpen;
    } else {
      collapsed = !collapsed;
      try {
        localStorage.setItem(key, String(collapsed));
      } catch {
        // Keep the in-memory preference for this page.
      }
    }
    render();
  });
  mobile.addEventListener("change", render);
  render();
  toggle.hidden = false;
})();
