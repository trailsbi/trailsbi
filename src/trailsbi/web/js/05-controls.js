/* ---------- collapsible details panes (the lineage and model views share one setting) ---------- */
var SIDE_KEY = "trailsbi.detailsPane";
var SIDES = Array.prototype.slice.call(document.querySelectorAll("aside.side"));
SIDES.forEach(function (side) {
  fill(side.querySelector(".side-hide"), icon("ui_hide", 18));
  fill(side.querySelector(".side-show-ic"), icon("ui_show", 18));
  side.querySelector(".side-hide").addEventListener("click", function () { setSide(true, true, side); });
  side.querySelector(".side-show").addEventListener("click", function () { setSide(false, true, side); });
});
function setSide(collapsed, remember, origin) {
  SIDES.forEach(function (side) {
    side.classList.toggle("collapsed", collapsed);
    side.querySelector(".side-hide").setAttribute("aria-expanded", String(!collapsed));
    side.querySelector(".side-show").setAttribute("aria-expanded", String(!collapsed));
  });
  if (remember) { try { localStorage.setItem(SIDE_KEY, collapsed ? "collapsed" : "expanded"); } catch (e) {} }
  if (origin) origin.querySelector(collapsed ? ".side-show" : ".side-hide").focus({preventScroll: true});
}
function setRailItem(text) { $("railItem").textContent = text ? "· " + trunc(text, 40) : ""; }
(function () {
  var saved = null;
  try { saved = localStorage.getItem(SIDE_KEY); } catch (e) {}
  // On a phone every canvas view (Lineage, Workspace, Model diagram) opens with Details closed to its side tab, so
  // the map and its zoom show first; the side tab opens it.
  if (saved === "collapsed" || (window.matchMedia && matchMedia("(max-width: 600px)").matches)) setSide(true, false);
  else if (saved === null) {            // first visit: the lineage map gets the full width
    var ls = $("side");
    ls.classList.add("collapsed");
    ls.querySelector(".side-hide").setAttribute("aria-expanded", "false");
    ls.querySelector(".side-show").setAttribute("aria-expanded", "false");
  }
})();

/* Type filter: nothing picked = show every type. The first click shows only
   that type; further clicks add or remove types; removing the last one, or
   pressing All, shows everything again. */
var typesBox = $("types");
state.typePick = new Set();
function applyTypePick() {
  state.types = new Set(state.typePick.size ? state.typePick : FILTERS.map(function (t) { return t.k; }));
}
var allBtn = document.createElement("button");
allBtn.className = "t-all";
allBtn.textContent = "All";
allBtn.title = "All types";
allBtn.addEventListener("click", function () {
  if (!state.typePick.size) return;
  state.typePick.clear(); applyTypePick(); syncControls(); render();
});
typesBox.appendChild(allBtn);
FILTERS.forEach(function (t) {
  var b = document.createElement("button");
  b.dataset.k = t.k;
  b.className = "t-" + (t.k === "parameter" ? "query" : t.k);
  b.appendChild(icon(t.icon, 16, "t-" + (t.k === "parameter" ? "query" : t.k)));
  b.setAttribute("aria-label", t.label);
  b.dataset.label = t.label;
  b.addEventListener("click", function () {
    if (state.typePick.has(t.k)) state.typePick.delete(t.k); else state.typePick.add(t.k);
    applyTypePick(); syncControls(); render();
  });
  typesBox.appendChild(b);
});
function syncControls() {
  var picking = state.typePick.size > 0;
  allBtn.classList.toggle("picked", !picking);
  allBtn.setAttribute("aria-pressed", String(!picking));
  typesBox.querySelectorAll("button[data-k]").forEach(function (b) {
    var on = state.typePick.has(b.dataset.k);
    b.classList.toggle("picked", on);
    b.classList.toggle("dim", picking && !on);
    b.setAttribute("aria-pressed", String(on));
    b.title = b.dataset.label;
  });
  ["dCompact", "dDetailed"].forEach(function (id) {
    var on = (id === "dCompact") === (state.dense === "compact");
    $(id).classList.toggle("on", on);
    $(id).setAttribute("aria-pressed", String(on));
  });
  $("optUnused").checked = state.hideUnused;
  $("optAuto").checked = state.hideAuto;
  $("optHidden").checked = state.hideHidden;
  $("optHome").checked = !!state.showHome;
  var changed = (state.hideUnused ? 1 : 0) + (state.hideAuto ? 0 : 1) + (state.hideHidden ? 1 : 0) + (state.showHome ? 1 : 0);
  fill($("viewBtn"), viewButtonKids(changed));
  $("viewBtn").title = changed ? changed + " view option" + (changed === 1 ? "" : "s") + " changed from the default" : "View options";
}
/* The "View options" button: eye, label, how many options differ from the default, chevron. */
function viewButtonKids(changed) {
  // On phones the label and chevron go and the eye stays, in a square button; aria-label keeps the name.
  ["viewBtn", "rpViewBtn", "mdViewBtn", "hvViewBtn"].forEach(function (id) { if ($(id)) $(id).setAttribute("aria-label", "View options"); });
  return [icon("ui_eye", 15), h("span", {"class": "vlabel"}, "View options"), h("span", {"class": "vcount"}, changed || ""),
          icon("ui_chev", 14, "chev")];
}
function setDensity(mode) {
  if (state.dense === mode) return;
  state.dense = mode;
  try { localStorage.setItem(DENSITY_KEY, mode); } catch (e) {}
  applyDensity();
  syncControls();
  render();
  if (WORKSPACE) wsRender();
}
$("dCompact").addEventListener("click", function () { setDensity("compact"); });
$("dDetailed").addEventListener("click", function () { setDensity("detailed"); });
$("optUnused").addEventListener("change", function (e) { state.hideUnused = e.target.checked; syncControls(); render(); });
$("optAuto").addEventListener("change", function (e) { state.hideAuto = e.target.checked; syncControls(); render(); });
$("optHidden").addEventListener("change", function (e) { state.hideHidden = e.target.checked; syncControls(); render(); });
$("aboutBtn").addEventListener("click", function () { var d = $("about"); if (d.showModal) d.showModal(); else d.setAttribute("open", ""); });
$("aboutClose").addEventListener("click", function () { $("about").close(); });
$("about").addEventListener("click", function (e) { if (e.target === this) this.close(); });   // click outside the card
$("optHome").addEventListener("change", function (e) {
  state.showHome = e.target.checked; wireEdges(state.showHome); syncControls(); render();
});
function setZoom(z) {
  state.zoom = Math.max(0.2, Math.min(2, z));
  $("zLevel").textContent = Math.round(state.zoom * 100) + "%";
  sizeSvg();
}
/* The zoom buttons act on whichever lineage view is showing: the map or the graph. */
function graphZoomBtn(f) { graphZoomAt(f, GV.w / 2, GV.h / 2); }
$("zIn").addEventListener("click", function () { if (graphOn()) graphZoomBtn(1.25); else setZoom(state.zoom * 1.25); });
$("zOut").addEventListener("click", function () { if (graphOn()) graphZoomBtn(1 / 1.25); else setZoom(state.zoom / 1.25); });
$("zLevel").addEventListener("click", function () { if (graphOn()) graphZoomBtn(1 / GV.k); else setZoom(1); });
/* Fit: the largest zoom at which the whole lineage is visible without scrolling. */
function fitLineage() {
  var cv = $("canvas");
  if (!L || !L.width || !L.height || !cv.clientWidth) return;
  setZoom(Math.min((cv.clientWidth - 16) / L.width, (cv.clientHeight - 16) / L.height, 1));
  cv.scrollTo(0, 0);
}
$("zFit").addEventListener("click", function () { if (graphOn()) { GV.autoFit = false; graphFit(); graphRun(); } else fitLineage(); });

/* Every menu stays on screen: when one opens (its hidden attribute goes), it moves sideways by as much as it
   would run past either edge of the window, 8px in. On a phone the View options menu ran off the left edge. */
/* The part of the screen a menu can show in: the window, cut down to any box around it that clips,
   like a scrolling pane, so a menu inside the Model diagram stays inside its pane too. */
function popBounds(pop) {
  var left = 0, right = document.documentElement.clientWidth;
  for (var el = pop.parentElement; el && el !== document.body; el = el.parentElement) {
    var o = getComputedStyle(el).overflowX;
    if (o === "visible") continue;
    var b = el.getBoundingClientRect();
    left = Math.max(left, b.left); right = Math.min(right, b.right);
  }
  return {left: left + 8, right: right - 8};
}
/* The design rule for phones: every popup and menu opens full width, like the Scope picker, from the content
   column's left edge to its right edge with 8px inside each, under the control that opened it (Appearance sits
   above the rail's foot). Fixed to the screen, so no wrapper or pane around it can narrow or clip it. */
var PHONE_POP = ["left", "right", "top", "bottom", "width", "max-height", "position"];
function phonePop(pop) {
  PHONE_POP.forEach(function (k) { pop.style.removeProperty(k); });
  if (pop.hidden || !(window.matchMedia && window.matchMedia("(max-width: 600px)").matches)) return false;
  if (pop.classList.contains("tb-filtermenu") && pop.getClientRects().length === 0) return false;   // closed
  var col = document.querySelector(".tb-main");
  if (!col) return false;
  var c = col.getBoundingClientRect(), vh = window.innerHeight;
  var opener = pop.id && document.querySelector('[aria-controls="' + pop.id + '"]');
  if (!opener && pop.previousElementSibling && pop.previousElementSibling.matches("button")) opener = pop.previousElementSibling;
  if (!opener) opener = pop.parentElement && pop.parentElement.querySelector("button");
  var o = opener ? opener.getBoundingClientRect() : c;
  // Set with priority, so they hold over the design system's own phone rule for these classes.
  function set(k, v) { pop.style.setProperty(k, v, "important"); }
  set("position", "fixed");
  // 8px from both edges: the content column's left, and the screen's right (the column's own right gutter
  // would otherwise make that side 16px).
  var left = Math.round(c.left + 8), right = Math.round(Math.min(c.right, document.documentElement.clientWidth) - 8);
  if (document.documentElement.clientWidth - c.right < 12) right = document.documentElement.clientWidth - 8;
  set("left", left + "px");
  set("right", "auto");
  set("width", (right - left) + "px");
  var foot = pop.closest(".rail-foot");
  if (foot) {                                              // Appearance: above the rail's foot
    var ft = foot.getBoundingClientRect().top;
    set("top", "auto");
    set("bottom", Math.max(8, Math.round(vh - ft + 6)) + "px");
    set("max-height", Math.max(160, Math.round(ft - 14)) + "px");
  } else {
    var top = Math.round(o.bottom + 6);
    set("top", top + "px");
    set("bottom", "auto");
    set("max-height", Math.max(160, vh - top - 8) + "px");
  }
  return true;
}
function fitPop(pop) {
  pop.style.translate = "";
  pop.style.maxWidth = "";
  if (phonePop(pop)) return;
  if (pop.hidden) return;
  var dx = 0, room = popBounds(pop);
  if (pop.getBoundingClientRect().width > room.right - room.left) pop.style.maxWidth = Math.max(160, room.right - room.left) + "px";
  for (var pass = 0; pass < 3; pass++) {                  // its width can change once it moves, so look again
    var r = pop.getBoundingClientRect(), step = 0;
    if (r.right > room.right) step = room.right - r.right;
    if (r.left + step < room.left) step = room.left - r.left;
    if (Math.abs(step) < 1) break;
    dx += step;
    pop.style.translate = Math.round(dx) + "px 0";
  }
}
function watchPops(root) {
  if (!window.MutationObserver) return;
  var seen = new MutationObserver(function (list) {
    list.forEach(function (m) {
      var el = m.target;
      if (el.nodeType === 1 && el.matches && el.matches(".pop, .tb-popover, .gset")) {
        fitPop(el);
        requestAnimationFrame(function () { fitPop(el); });   // again once its rows are filled in
      }
    });
  });
  seen.observe(root, {attributes: true, attributeFilter: ["hidden"], subtree: true});
  window.addEventListener("resize", function () { root.querySelectorAll(".pop:not([hidden]), .tb-popover:not([hidden]), .gset:not([hidden]), .tb-filtermenu").forEach(fitPop); });
}
watchPops(document.body);

/* toolbar menus (View options): one open at a time, close on outside click or Esc */
function closeMenus(except) {
  if (except !== "appearPop" && !$("appearPop").hidden) openAppearance(false);
  [["viewPop", "viewBtn"], ["mdViewPop", "mdViewBtn"], ["mdSortPop", "mdSortBtn"], ["rpViewPop", "rpViewBtn"], ["hvViewPop", "hvViewBtn"], ["scopePop", "scopeBtn"]].forEach(function (m) {
    if (m[0] === except || $(m[0]).hidden) return;
    $(m[0]).hidden = true;
    $(m[1]).setAttribute("aria-expanded", "false");
  });
  document.querySelectorAll(".dexp-pop").forEach(function (p) {     // one per diagram
    if (p.hidden) return;
    p.hidden = true;
    p.parentNode.querySelector(".dexp-btn").setAttribute("aria-expanded", "false");
  });
}
$("viewBtn").addEventListener("click", function (e) {
  e.stopPropagation();
  var open = $("viewPop").hidden;
  closeMenus("viewPop");
  $("viewPop").hidden = !open;
  $("viewBtn").setAttribute("aria-expanded", String(open));
});
$("viewPop").addEventListener("click", function (e) { e.stopPropagation(); });
document.addEventListener("click", function () { closeMenus(); });
document.addEventListener("keydown", function (e) {
  if (e.key !== "Escape") return;
  var open = !$("viewPop").hidden ? "viewBtn" : !$("mdViewPop").hidden ? "mdViewBtn" : !$("rpViewPop").hidden ? "rpViewBtn" :
             !$("hvViewPop").hidden ? "hvViewBtn" : !$("scopePop").hidden ? "scopeBtn" :
             !$("mdSortPop").hidden ? "mdSortBtn" : null;
  if (open) { closeMenus(); $(open).focus(); return; }
  var t = e.target;
  if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA")) return;
  if (openTab() === "graph" && state.focus) { state.focus = null; applyFocus(); emptyPanel(); }
});

svg.addEventListener("click", function (e) {
  var na = e.target.closest("g.nact");
  if (na) { e.stopPropagation(); clearSearch(); runNodeAction(na.getAttribute("data-act"), byId.get(na.getAttribute("data-id"))); return; }
  var g = e.target.closest("g.n");
  if (g) { clearSearch(); focusNode(g.__id, false); }
  else { state.focus = null; applyFocus(); emptyPanel(); }
});
svg.addEventListener("keydown", function (e) {
  var na = e.target.closest && e.target.closest("g.nact");
  if (na && (e.key === "Enter" || e.key === " ")) {
    e.preventDefault(); clearSearch();
    runNodeAction(na.getAttribute("data-act"), byId.get(na.getAttribute("data-id")));
    return;
  }
  var g = e.target.closest && e.target.closest("g.n");
  if (g && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); clearSearch(); focusNode(g.__id, false); }
});
document.addEventListener("click", function (e) {
  var a = e.target.closest("a[data-go]");
  if (a) { e.preventDefault(); go(a.dataset.go); }
});

var hits = [];
function applySearch() {
  var q = state.query;
  hits = [];
  nodeEls.forEach(function (el, id) {
    var n = byId.get(id);
    var m = !!q && (n.label.toLowerCase().indexOf(q) >= 0 || (n.table || "").toLowerCase() + "[" + n.label.toLowerCase() + "]" === q);
    el.classList.toggle("match", m);
    if (m) hits.push(id);
  });
  svg.classList.toggle("searching", !!q);
  updateSearchUi();
  if (typeof graphOnSearch === "function") graphOnSearch();
}
