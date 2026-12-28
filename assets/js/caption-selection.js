(() => {
  let selectingCaption = false;
  const isCaptionEvent = (event) => event.target.closest?.(".pswp__dynamic-caption");

  const start = (event) => {
    if (isCaptionEvent(event)) selectingCaption = true;
    if (selectingCaption) event.stopPropagation();
  };

  const move = (event) => {
    if (selectingCaption) event.stopPropagation();
  };

  const end = (event) => {
    if (!selectingCaption) return;
    event.stopPropagation();
    if (event.type.endsWith("up") || event.type.endsWith("end") || event.type.endsWith("cancel")) {
      selectingCaption = false;
    }
  };

  for (const type of ["pointerdown", "mousedown", "touchstart"]) {
    document.addEventListener(type, start, true);
  }
  for (const type of ["pointermove", "mousemove", "touchmove"]) {
    document.addEventListener(type, move, true);
  }
  for (const type of ["pointerup", "pointercancel", "mouseup", "touchend", "touchcancel"]) {
    document.addEventListener(type, end, true);
  }
  window.addEventListener("blur", () => { selectingCaption = false; });
})();
