(() => {
  const slideshow = document.querySelector("[data-home-slideshow]");
  if (!slideshow || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const slides = Array.from(slideshow.querySelectorAll(".home-slide-link"));
  if (slides.length < 2) return;

  let activeIndex = 0;
  let timer;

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
    if (!document.hidden) timer = window.setTimeout(advance, 6500);
  };

  const advance = () => {
    let attempts = 0;
    let nextIndex;
    do {
      nextIndex = (activeIndex + 1 + attempts) % slides.length;
      attempts += 1;
    } while (attempts <= slides.length && slides[nextIndex].querySelector("img").dataset.failed === "true");

    const next = slides[nextIndex];
    const nextImage = next.querySelector("img");
    prepareImage(nextImage);

    const activate = () => {
      slides[activeIndex].classList.remove("is-active");
      next.classList.add("is-active");
      activeIndex = nextIndex;
      schedule();
    };

    if (nextImage.complete) {
      if (nextImage.naturalWidth > 0) activate();
      else {
        nextImage.dataset.failed = "true";
        activeIndex = nextIndex;
        schedule();
      }
      return;
    }

    nextImage.addEventListener("load", activate, { once: true });
    nextImage.addEventListener("error", () => {
      nextImage.dataset.failed = "true";
      activeIndex = nextIndex;
      schedule();
    }, { once: true });
  };

  document.addEventListener("visibilitychange", schedule);
  schedule();
})();
