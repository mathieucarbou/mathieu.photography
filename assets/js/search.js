(() => {
  const dialog = document.getElementById("site-search");
  const toggle = document.getElementById("search-toggle");
  const input = document.getElementById("site-search-input");
  const results = document.getElementById("site-search-results");
  const hint = document.getElementById("site-search-hint");
  const data = document.getElementById("site-search-index");
  if (!dialog || !toggle || !input || !results || !data) return;

  const flatten = (nodes, output = []) => {
    for (const node of nodes) {
      output.push({ title: node.title, url: node.url });
      if (node.children) flatten(node.children, output);
    }
    return output;
  };
  let searchIndex = JSON.parse(data.textContent);
  if (typeof searchIndex === "string") searchIndex = JSON.parse(searchIndex);
  const entries = flatten(searchIndex).filter((entry) => typeof entry.title === "string" && typeof entry.url === "string");
  const normalized = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase();
  const baseUrl = new URL(dialog.dataset.baseUrl, window.location.origin);

  const renderResults = () => {
    const query = normalized(input.value.trim());
    results.replaceChildren();
    if (!query) {
      hint.hidden = false;
      return;
    }
    const matches = entries.filter((entry) => normalized(entry.title).includes(query)).slice(0, 30);
    hint.hidden = matches.length > 0;
    if (!matches.length) hint.textContent = "No matching collection or gallery.";
    for (const match of matches) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.href = new URL(match.url.replace(/^\/+/, ""), baseUrl).href;
      link.textContent = match.title;
      link.addEventListener("click", () => dialog.close());
      item.append(link);
      results.append(item);
    }
  };

  toggle.addEventListener("click", () => {
    dialog.showModal();
    input.focus();
  });
  input.addEventListener("input", renderResults);
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
})();
