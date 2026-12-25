// Runs before the page is drawn, so it never flashes the wrong colours.
(() => {
  let saved = null;
  try { saved = localStorage.getItem("akasha-theme"); } catch { /* storage is off */ }
  const dark = saved ? saved === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
})();
