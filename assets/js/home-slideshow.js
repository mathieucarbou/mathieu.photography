(() => {
  const slideshow = document.querySelector("[data-home-slideshow]");
  if (!slideshow) return;

  const slides = Array.from(slideshow.querySelectorAll(".home-slide-link"));
  if (slides.length < 2) return;

  const previousButton = slideshow.querySelector(".slideshow-previous");
  const nextButton = slideshow.querySelector(".slideshow-next");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let activeIndex = Math.max(0, slides.findIndex((slide) => slide.classList.contains("is-active")));
  let timer;
  let navigationId = 0;

  const prepareImage = (image) => {
    if (image.dataset.srcsetReady) return;
    const small = image.dataset.srcSmall;
    const large = image.dataset.srcLarge;
    const smallWidth = image.dataset.smallWidth || "640";
    const largeWidth = image.dataset.largeWidth || smallWidth;
    if (small && large) image.setAttribute("srcset", `${small} ${smallWidth}w, ${large} ${largeWidth}w`);
    image.sizes = "(min-width: 1620px) 1568px, 100vw";
    if (!image.getAttribute("src") && small) image.src = small;
    image.dataset.srcsetReady = "true";
  };

  prepareImage(slides[activeIndex].querySelector("img"));

  const schedule = () => {
    window.clearTimeout(timer);
    if (!reducedMotion && !document.hidden) timer = window.setTimeout(() => navigate(1, true), 6500);
  };

  const findNextIndex = (direction) => {
    for (let offset = 1; offset <= slides.length; offset += 1) {
      const index = (activeIndex + direction * offset + slides.length) % slides.length;
      if (slides[index].querySelector("img").dataset.failed !== "true") return index;
    }
    return activeIndex;
  };

  const navigate = (direction, automatic = false) => {
    const nextIndex = findNextIndex(direction);
    if (nextIndex === activeIndex) {
      if (automatic) schedule();
      return;
    }

    const next = slides[nextIndex];
    const nextImage = next.querySelector("img");
    const currentNavigationId = ++navigationId;
    prepareImage(nextImage);

    const activate = () => {
      if (currentNavigationId !== navigationId) return;
      slides[activeIndex].classList.remove("is-active");
      next.classList.add("is-active");
      activeIndex = nextIndex;
      if (automatic) schedule();
    };

    const handleError = () => {
      if (currentNavigationId !== navigationId) return;
      nextImage.dataset.failed = "true";
      navigate(direction, automatic);
    };

    if (nextImage.complete) {
      if (nextImage.naturalWidth > 0) activate();
      else handleError();
      return;
    }

    nextImage.addEventListener("load", activate, { once: true });
    nextImage.addEventListener("error", handleError, { once: true });
  };

  previousButton?.addEventListener("click", () => navigate(-1));
  nextButton?.addEventListener("click", () => navigate(1));
  document.addEventListener("visibilitychange", schedule);
  prepareImage(slides[activeIndex].querySelector("img"));
  schedule();
})();
