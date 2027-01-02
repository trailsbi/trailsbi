/* ----- Dock (canvas toolbar boards, 2 Jan 2027) -----
   Every canvas toolbar (Lineage Map and Graph, Workspace, Model Diagram) ends with Dock: a small column of three
   icon buttons to its left, stacked like the toolbar, that moves the toolbar along the canvas's right edge: Top,
   Right (the default, the middle of the edge) and Bottom, each named only in a tooltip. One choice for every
   toolbar, kept for the next visit. The column stays small on phones too, as the canvas boards show it.
   The toolbar rests see-through and shows in full on hover or keyboard focus; on touch screens the first tap
   shows it in full, and a tap outside lets it rest again. */
var DOCK_KEY = "trailsbi.dock";
var DOCK_OPTS = [["top", "Top"], ["center", "Right"], ["bottom", "Bottom"]];
function dockAt() {
  var v = null;
  try { v = localStorage.getItem(DOCK_KEY); } catch (e) {}
  return v === "top" || v === "bottom" ? v : "center";
}
function dockName(at) { return DOCK_OPTS.filter(function (o) { return o[0] === at; })[0][1]; }
function applyDock() {
  var at = dockAt();
  document.querySelectorAll(".maptools").forEach(function (t) {
    t.classList.toggle("dock-top", at === "top");
    t.classList.toggle("dock-bottom", at === "bottom");
    var b = t.querySelector(".mt-dock");
    if (b) b.setAttribute("aria-label", "Dock the toolbar, now " + dockName(at).toLowerCase());
  });
}
function fillDock(pop) {
  var at = dockAt();
  fill(pop, DOCK_OPTS.map(function (o) {
    var on = o[0] === at, side = o[0] === "center" ? "right" : o[0];
    return h("button", {type: "button", "class": "dock-opt", role: "menuitemradio", "aria-checked": String(on),
                        "aria-label": "Dock " + side, "data-tip": o[1], "data-dock-at": o[0]}, icon("dock_" + side, 16));
  }));
}
document.querySelectorAll(".mt-dock").forEach(function (b) {
  var pop = $(b.getAttribute("aria-controls")), bar = b.closest(".maptools");
  b.addEventListener("click", function (e) {
    e.stopPropagation();
    var open = pop.hidden;
    closeMenus(pop.id);
    if (open) fillDock(pop);
    pop.hidden = !open;
    b.setAttribute("aria-expanded", String(open));
    bar.classList.toggle("dock-open", open);
    if (open && e.detail === 0) {                          // opened from the keyboard: focus the current pick
      var cur = pop.querySelector('[aria-checked="true"]');
      if (cur) cur.focus();
    }
  });
  pop.addEventListener("keydown", function (e) {            // Up and Down move along the column
    if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
    var items = Array.prototype.slice.call(pop.querySelectorAll(".dock-opt")), i = items.indexOf(document.activeElement);
    e.preventDefault();
    items[(i + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length].focus();
  });
  pop.addEventListener("click", function (e) {
    e.stopPropagation();
    var item = e.target.closest && e.target.closest("[data-dock-at]");
    if (!item) return;
    try { localStorage.setItem(DOCK_KEY, item.getAttribute("data-dock-at")); } catch (err) {}
    applyDock();
    closeMenus();
    if (e.detail === 0) b.focus();                         // back to Dock after a pick made from the keyboard
  });
});
document.querySelectorAll(".maptools").forEach(function (t) {
  var swallow = false;
  t.addEventListener("pointerdown", function (e) {
    if (e.pointerType !== "touch" || t.classList.contains("awake")) return;
    t.classList.add("awake");                              // the first tap only shows the toolbar in full
    swallow = true;
    e.preventDefault();
    e.stopPropagation();
  }, true);
  t.addEventListener("click", function (e) {
    if (!swallow) return;
    swallow = false;
    e.preventDefault();
    e.stopPropagation();
  }, true);
});
document.addEventListener("pointerdown", function (e) {
  document.querySelectorAll(".maptools.awake").forEach(function (t) {
    if (!t.contains(e.target)) t.classList.remove("awake");
  });
}, true);
applyDock();
