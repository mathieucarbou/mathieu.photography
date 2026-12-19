(() => {
  const items = [...document.querySelectorAll(".gallery-video-item[data-gallery-video-src]")];
  if (!items.length) return;

  const previews = items.map((item) => item.querySelector(".gallery-video-preview")).filter(Boolean);
  const loadPreview = (video) => {
    if (video.dataset.loaded) return;
    video.dataset.loaded = "true";
    video.preload = "metadata";
    video.src = video.dataset.videoSrc;
    video.addEventListener("loadedmetadata", () => {
      if (Number.isFinite(video.duration) && video.duration > 0) {
        video.currentTime = Math.min(1, video.duration / 2);
      }
    }, { once: true });
    video.addEventListener("seeked", () => video.pause(), { once: true });
    video.addEventListener("error", () => {
      video.closest("figure")?.classList.add("video-preview-unavailable");
    }, { once: true });
  };

  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          loadPreview(entry.target);
          observer.unobserve(entry.target);
        }
      });
    }, { rootMargin: "300px" });
    previews.forEach((video) => observer.observe(video));
  } else {
    previews.forEach(loadPreview);
  }

  const dialog = document.createElement("dialog");
  dialog.className = "gallery-video-dialog";
  dialog.setAttribute("aria-label", "Video player");
  dialog.innerHTML = `
    <button class="gallery-video-close" type="button" aria-label="Close video">×</button>
    <video controls playsinline autoplay></video>
  `;
  document.body.append(dialog);

  const player = dialog.querySelector("video");
  const close = () => {
    player.pause();
    player.removeAttribute("src");
    player.load();
  };

  dialog.addEventListener("close", close);
  dialog.querySelector(".gallery-video-close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });

  document.addEventListener("click", (event) => {
    const item = event.target.closest?.(".gallery-video-item[data-gallery-video-src]");
    if (!item) return;
    event.preventDefault();
    event.stopPropagation();
    event.stopImmediatePropagation();

    const src = item.dataset.galleryVideoSrc;
    player.src = src;
    player.muted = false;
    dialog.setAttribute("aria-label", item.title || "Video player");
    dialog.showModal();
    player.play().catch(() => {});
  }, true);
})();
