(() => {
  const button = document.getElementById("theme-toggle");
  if (!button || !window.siteTheme) return;

  const modes = ["system", "light", "dark"];
  const icons = {
    system: '<rect x="3" y="4" width="18" height="13" rx="2" stroke="currentColor" stroke-width="1.7"/><path d="M8 21h8M12 17v4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
    light: '<circle cx="12" cy="12" r="4" stroke="currentColor" stroke-width="1.7"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
    dark: '<path d="M20.2 15.1A8.5 8.5 0 0 1 8.9 3.8 8.5 8.5 0 1 0 20.2 15.1Z" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
  };
  const labels = { system: "System", light: "Light", dark: "Dark" };
  const icon = button.querySelector(".theme-icon");

  const update = () => {
    const mode = window.siteTheme.mode;
    icon.innerHTML = icons[mode];
    button.setAttribute("aria-label", `Theme: ${labels[mode]}`);
    button.title = `Theme: ${labels[mode]}`;
  };

  update();
  button.addEventListener("click", () => {
    const index = modes.indexOf(window.siteTheme.mode);
    window.siteTheme.mode = modes[(index + 1) % modes.length];
    window.siteTheme.apply(window.siteTheme.mode);
    try { localStorage.setItem("theme-mode", window.siteTheme.mode); } catch (_) {}
    update();
  });
})();
