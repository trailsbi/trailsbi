// SPDX-License-Identifier: Apache-2.0
/* Phones (600px and less, the design system's tb-appbar__searchbtn): the search field leaves the app bar for a
   search button at its right end. A tap opens the field across the bar, with focus in it, and the button turns
   into a close button; Escape on an empty field folds it back. (The type filters are the Filters button and its
   line on every width since the view headers of 1 Jan 2027: 23-viewhead.js.) */
(function () {
  var bar = document.querySelector(".tb-appbar"), btn = $("qOpen");
  if (!bar || !btn) return;
  function open(yes) {
    bar.classList.toggle("tb-appbar--search-open", yes);
    btn.setAttribute("aria-expanded", String(yes));
    btn.setAttribute("aria-label", yes ? "Close search" : "Search");
    btn.title = yes ? "Close search" : "Search";
    fill(btn, icon(yes ? "ui_close" : "ui_search", 17));
    if (yes) { $("q").focus(); $("q").select(); }
  }
  btn.addEventListener("click", function () { open(!bar.classList.contains("tb-appbar--search-open")); });
  $("q").addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !$("q").value && bar.classList.contains("tb-appbar--search-open")) { open(false); btn.focus(); }
  });
})();

/* A section's own search on phones (the design system's tb-sectionhead): the field folds into an icon at the
   right end, and a tap gives it a full-width row under the title, with the cursor in it. */
function sectionSearch(bar, yes) {
  var btn = bar.querySelector(".tb-sectionhead__searchbtn"), q = bar.querySelector("input");
  bar.classList.toggle("tb-sectionhead--search-open", yes);
  btn.setAttribute("aria-expanded", String(yes));
  btn.setAttribute("aria-label", yes ? "Close search" : "Search visuals");
  btn.title = yes ? "Close search" : "Search visuals";
  fill(btn, icon(yes ? "ui_close" : "ui_search", 16));
  if (yes && q) { q.focus(); q.select(); }
}
document.addEventListener("click", function (e) {
  var btn = e.target.closest && e.target.closest(".tb-sectionhead__searchbtn");
  if (!btn) return;
  var bar = btn.closest(".tb-sectionhead");
  sectionSearch(bar, !bar.classList.contains("tb-sectionhead--search-open"));
});
document.addEventListener("keydown", function (e) {
  var bar = e.key === "Escape" && e.target.closest && e.target.closest(".tb-sectionhead--search-open");
  if (bar && !e.target.value) { sectionSearch(bar, false); bar.querySelector(".tb-sectionhead__searchbtn").focus(); }
});
