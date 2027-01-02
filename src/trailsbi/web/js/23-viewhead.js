// SPDX-License-Identifier: Apache-2.0
/* ---------- View headers (the design system's View headers, approved 1 Jan 2027) ----------
   Filters: a button in the title row that only shows or hides the filter line under it, which holds the kind
   toggles (All, then one icon per kind). When All is not picked the button shows how many kinds are, and it
   reads as pressed while the line is open. One open or closed state for Lineage, Model and Workspace.
   The description: on narrow pages and phones it moves into an info icon after the title, shown on tap or hover. */
var FLINE_KEY = "trailsbi.filterLine";
state.flineOpen = (function () { try { return localStorage.getItem(FLINE_KEY) === "open"; } catch (e) { return false; } })();
/* The kind toggles of the open view, or null when the view has none. */
function filterBox() {
  var t = openTab();
  if (t === "graph") return $("types");
  if (t === "ws") return $("wsTypes");
  if (t === "model" && state.mdMode !== "diagram") return $("mdTypes");
  return null;
}
function syncFilters() {
  var box = filterBox(), btn = $("fltBtn");
  btn.hidden = !box;
  ["types", "mdTypes", "wsTypes"].forEach(function (id) { $(id).hidden = !box || $(id) !== box; });
  $("filterLine").hidden = !box || !state.flineOpen;
  btn.setAttribute("aria-expanded", String(!!box && state.flineOpen));
  btn.classList.toggle("on", !!box && state.flineOpen);
  if (!box) return;
  var picked = box.querySelectorAll('button[data-k][aria-pressed="true"]').length;
  var all = box.querySelector("button:not([data-k])");
  var allOn = !picked || (all && all.getAttribute("aria-pressed") === "true");
  $("fltCount").hidden = allOn;
  $("fltCount").textContent = allOn ? "" : String(picked);
  btn.setAttribute("aria-label", "Filters" + (allOn ? "" : ", " + picked + " picked"));
}
$("fltBtn").addEventListener("click", function () {
  state.flineOpen = !state.flineOpen;
  try { localStorage.setItem(FLINE_KEY, state.flineOpen ? "open" : "closed"); } catch (e) {}
  syncFilters();
});
if (window.MutationObserver) {
  var flineSeen = new MutationObserver(function () { syncFilters(); });
  ["types", "mdTypes", "wsTypes"].forEach(function (id) {
    flineSeen.observe($(id), {attributes: true, attributeFilter: ["aria-pressed"], subtree: true, childList: true});
  });
}
/* The description behind an info icon on narrow pages: a tap opens it under the title, a second tap or Escape
   closes it. */
$("viewInfo").addEventListener("click", function (e) {
  e.stopPropagation();
  var open = this.getAttribute("aria-expanded") !== "true";
  this.setAttribute("aria-expanded", String(open));
  $("viewHead").classList.toggle("desc-open", open);
});
document.addEventListener("click", function () {
  $("viewInfo").setAttribute("aria-expanded", "false");
  $("viewHead").classList.remove("desc-open");
});
document.addEventListener("keydown", function (e) {
  if (e.key !== "Escape" || !$("viewHead").classList.contains("desc-open")) return;
  $("viewInfo").setAttribute("aria-expanded", "false");
  $("viewHead").classList.remove("desc-open");
});
syncFilters();
