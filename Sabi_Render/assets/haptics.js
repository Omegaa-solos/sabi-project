// Keep all actions native. Only give feedback for direct touch taps.
if (typeof navigator.vibrate === "function") {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  document.addEventListener("click", event => {
    if (!event.isTrusted || reduced.matches || event.defaultPrevented) return;
    if (event.pointerType !== "touch" && !event.sourceCapabilities?.firesTouchEvents) return;
    const control = event.target.closest("button, a[href], summary, input[type=radio], input[type=checkbox]");
    if (!control || control.matches(":disabled, [aria-disabled=true]")) return;
    navigator.vibrate(control.matches("button[type=submit], button:not([type])") ? 16 : 9);
  });
}
