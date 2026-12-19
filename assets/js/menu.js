(() => {
  const menu = document.getElementById("menu");
  const header = document.querySelector("body > header");
  const menuButton = document.getElementById("menu-toggle");
  if (!menu || !header) return;

  const positionMenu = () => {
    const anchor = menuButton || header;
    const top = Math.ceil(anchor.getBoundingClientRect().bottom + 8);
    menu.style.setProperty("--site-menu-top", `${top}px`);
  };

  menuButton?.addEventListener("click", (event) => {
    event.preventDefault();
    const opening = menu.classList.contains("hidden");
    menu.classList.toggle("hidden", !opening);
    menuButton.setAttribute("aria-expanded", String(opening));
    menuButton.querySelector(".icon-menu")?.classList.toggle("hidden", opening);
    menuButton.querySelector(".icon-close")?.classList.toggle("hidden", !opening);
    if (opening) window.requestAnimationFrame(positionMenu);
  });
  window.addEventListener("resize", positionMenu);
  positionMenu();

  menu.querySelectorAll("[data-menu-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const children = document.getElementById(button.getAttribute("aria-controls"));
      const expanded = button.getAttribute("aria-expanded") === "true";
      button.setAttribute("aria-expanded", String(!expanded));
      if (children) children.hidden = expanded;
    });
  });
})();
