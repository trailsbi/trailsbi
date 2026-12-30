// SPDX-License-Identifier: Apache-2.0
/* Phones (600px and less, the design system's tb-filterbtn and tb-appbar__searchbtn).

   Type filters: each toolbar's row of type chips (Lineage, Model, Workspace) folds into one filter button with
   a vertical list. The list mirrors the chips: All first, then each type with its icon and name; picking one
   presses that chip, so it filters exactly as the chips do. The button has a dot whenever the filter is
   anything other than All.

   Search: the field leaves the app bar for a search button at its right end. A tap opens the field across the
   bar, with focus in it, and the button turns into a close button; Escape on an empty field folds it back. */
function phoneTypeFilter(box) {
  var btn = h("button", {"class": "tb-filterbtn", type: "button", "aria-haspopup": "menu", "aria-expanded": "false",
                         "aria-label": "Filter types: All", title: "Filter types"}, icon("filter", 16));
  var menu = h("div", {"class": "tb-menu tb-filtermenu", role: "menu", "aria-label": box.getAttribute("aria-label")});
  var wrap = h("span", {"class": "tb-filterbtn-wrap types-phone"}, [btn, menu]);
  box.parentNode.insertBefore(wrap, box.nextSibling);
  function chips() { return Array.from(box.querySelectorAll("button[data-k]")).filter(function (c) { return !c.hidden; }); }
  function picked() { return chips().filter(function (c) { return c.getAttribute("aria-pressed") === "true"; }); }
  function name(c) { return c.getAttribute("aria-label") || c.getAttribute("title") || c.textContent; }
  function build() {
    var on = picked(), all = box.querySelector("button:not([data-k])");
    fill(menu, [h("button", {"class": "tb-menu__item", role: "menuitemradio", type: "button", "aria-checked": String(!on.length),
                             "data-all": "1"}, "All")].concat(chips().map(function (c) {
      var ic = c.querySelector("svg");
      return h("button", {"class": "tb-menu__item", role: "menuitemcheckbox", type: "button", "data-k": c.getAttribute("data-k"),
                          "aria-checked": String(c.getAttribute("aria-pressed") === "true")},
               [ic ? h("span", {"class": "tf-ic", style: c.style.getPropertyValue("--c") ? "color:" + c.style.getPropertyValue("--c") : null},
                       ic.cloneNode(true)) : null, name(c)]);
    })));
    menu.onclick = function (e) {
      e.stopPropagation();
      var it = e.target.closest && e.target.closest(".tb-menu__item");
      if (!it) return;
      if (it.hasAttribute("data-all")) { if (all) all.click(); }
      else { var c = box.querySelector('button[data-k="' + it.getAttribute("data-k") + '"]'); if (c) c.click(); }
    };
  }
  function sync() {
    wrap.hidden = box.hidden;
    var on = picked();
    btn.classList.toggle("tb-filterbtn--active", on.length > 0);
    btn.setAttribute("aria-label", "Filter types: " + (on.length ? on.map(name).join(", ") : "All"));
    if (btn.getAttribute("aria-expanded") === "true") build();
  }
  function open(yes) { btn.setAttribute("aria-expanded", String(yes)); if (yes) { build(); fitPop(menu); } }
  btn.addEventListener("click", function (e) { e.stopPropagation(); closeMenus(); open(btn.getAttribute("aria-expanded") !== "true"); });
  document.addEventListener("click", function () { open(false); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && btn.getAttribute("aria-expanded") === "true") { open(false); btn.focus(); } });
  if (window.MutationObserver) {
    new MutationObserver(sync).observe(box, {attributes: true, attributeFilter: ["hidden", "aria-pressed"], subtree: true, childList: true});
  }
  sync();
}
["types", "mdTypes", "wsTypes"].forEach(function (id) { if ($(id)) phoneTypeFilter($(id)); });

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
