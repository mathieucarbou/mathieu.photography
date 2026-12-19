(() => {
  const control = document.getElementById("display-size-control");
  const toggle = document.getElementById("display-size-toggle");
  const panel = document.getElementById("display-size-panel");
  const label = document.getElementById("display-size-label");
  const select = document.getElementById("display-size-select");
  const gallery = document.querySelector("#gallery");
  const hasCards = Boolean(document.querySelector("section.galleries"));
  const view = gallery ? "photos" : hasCards ? "cards" : null;
  if (!control || !toggle || !panel || !label || !select || !view) return;

  control.hidden = false;
  const key = view === "photos" ? "gallery-photo-scale" : "gallery-card-scale";
  label.textContent = view === "photos" ? "Photo size" : "Card size";
  toggle.setAttribute("aria-label", label.textContent);
  toggle.title = label.textContent;

  const readScale = () => {
    try {
      const saved = localStorage.getItem(key);
      if (["0.25", "0.5", "1", "1.5", "2"].includes(saved)) return saved;
    } catch (_) {}
    return "1";
  };

  const applyScale = (value) => {
    const scale = Number(value);
    select.value = String(scale);
    if (view === "photos") {
      window.siteGalleryPhotoScale = scale;
      window.dispatchEvent(new Event("resize"));
    } else {
      document.documentElement.style.setProperty("--gallery-card-size", `${256 * scale}px`);
    }
    try { localStorage.setItem(key, String(scale)); } catch (_) {}
  };

  applyScale(readScale());

  toggle.addEventListener("click", () => {
    panel.hidden = !panel.hidden;
    toggle.setAttribute("aria-expanded", String(!panel.hidden));
    if (!panel.hidden) select.focus();
  });
  select.addEventListener("change", () => applyScale(select.value));
  document.addEventListener("click", (event) => {
    if (!control.contains(event.target)) {
      panel.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !panel.hidden) {
      panel.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
      toggle.focus();
    }
  });
})();
