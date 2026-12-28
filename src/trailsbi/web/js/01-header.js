/* ---------- header ---------- */
var MODELS = D.meta.models || [], REPORTS = D.meta.reports || [];
var MODEL_BY_KEY = new Map(MODELS.map(function (m) { return [m.key, m]; }));
function plural(nm, one, many) { return nm + " " + (nm === 1 ? one : many); }
/* When the page was made, as the app bar and About say it: "26 Dec 2026, 04:43". */
var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function shownDate(s) {
  var m = /^(\d{4})-(\d\d)-(\d\d) (\d\d:\d\d)$/.exec(s || "");
  return m ? +m[3] + " " + MONTHS[+m[2] - 1] + " " + m[1] + ", " + m[4] : (s || "");
}
$("metaGen").textContent = "Generated " + shownDate(D.meta.generated);
$("aboutGen").textContent = shownDate(D.meta.generated);   // the app bar drops the line when it is narrow

/* Appearance: Theme (Light, Dark) and Icons (Colour, Mono), in a popover from the app bar. The theme follows
   the system's light or dark setting until one is picked; both choices are remembered. Views that draw on a
   canvas read the colours when they draw, so they redraw through appearanceChanged. */
var THEME_KEY = "trailsbi.theme", ICONS_KEY = "trailsbi.icons";
var appearanceHooks = [];
function appearanceChanged() { appearanceHooks.forEach(function (f) { f(); }); }
function systemDark() { return !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches); }
function themeNow() { return document.documentElement.getAttribute("data-theme") || (systemDark() ? "dark" : "light"); }
function iconsNow() { return document.documentElement.getAttribute("data-icons") === "mono" ? "mono" : "colour"; }
function syncAppearance() {
  var dark = themeNow() === "dark", mono = iconsNow() === "mono";
  $("thLight").setAttribute("aria-pressed", String(!dark));
  $("thDark").setAttribute("aria-pressed", String(dark));
  $("icColour").setAttribute("aria-pressed", String(!mono));
  $("icMono").setAttribute("aria-pressed", String(mono));
  $("appearLabel").textContent = (dark ? "Dark" : "Light") + " · " + (mono ? "Mono" : "Colour");
}
function remember(key, value) { try { localStorage.setItem(key, value); } catch (e) {} }
function setTheme(t, keep) {
  if (t) document.documentElement.setAttribute("data-theme", t);
  else document.documentElement.removeAttribute("data-theme");
  if (keep) remember(THEME_KEY, t);
  syncAppearance();
}
function setIcons(v, keep) {
  if (v === "mono") document.documentElement.setAttribute("data-icons", "mono");
  else document.documentElement.removeAttribute("data-icons");
  if (keep) remember(ICONS_KEY, v);
  syncAppearance();
}
document.querySelectorAll(".appear-ic, .rail .rail-ic, .seg-ic").forEach(function (el) {
  el.insertBefore(icon(el.getAttribute("data-icon"), +el.getAttribute("data-size") || 18), el.firstChild);
});
(function () {
  var saved = null, icons = null;
  try { saved = localStorage.getItem(THEME_KEY); icons = localStorage.getItem(ICONS_KEY); } catch (e) {}
  setTheme(saved === "dark" || saved === "light" ? saved : null, false);
  setIcons(icons === "mono" ? "mono" : "colour", false);
  if (window.matchMedia) {
    var mq = window.matchMedia("(prefers-color-scheme: dark)");
    if (mq.addEventListener) mq.addEventListener("change", function () { syncAppearance(); appearanceChanged(); });
  }
})();
/* When the sidebar shows icons only, Appearance and About move to its foot, below Summary; on wider screens
   they go back to the app bar. The same buttons move, so their handlers and the menu stay as they are. */
(function () {
  var foot = $("railFoot"), end = document.querySelector(".tb-appbar__end");
  if (!foot || !end || !window.matchMedia) return;
  var appear = $("themeBtn").parentNode, about = $("aboutBtn");
  var mq = window.matchMedia("(max-width: 860px)");
  function place() {
    var rail = mq.matches;
    if (!$("appearPop").hidden) openAppearance(false);
    (rail ? foot : end).appendChild(appear);
    (rail ? foot : end).appendChild(about);
    foot.hidden = !rail;
  }
  place();
  if (mq.addEventListener) mq.addEventListener("change", place); else if (mq.addListener) mq.addListener(place);
})();
/* The Icons help sits behind the info icon at the right of its heading (the design system's tb-hint). */
function appearHint(open) {
  $("appearHint").setAttribute("aria-expanded", String(open));
  $("appearHintText").hidden = !open;
}
function openAppearance(open, focusBack) {
  if (!open) appearHint(false);
  $("appearPop").hidden = !open;
  $("themeBtn").setAttribute("aria-expanded", String(open));
  if (!open && focusBack) $("themeBtn").focus();
}
$("themeBtn").addEventListener("click", function (e) {
  e.stopPropagation();
  var open = $("appearPop").hidden;
  closeMenus("appearPop");
  openAppearance(open);
});
$("appearPop").addEventListener("click", function (e) {
  e.stopPropagation();
  var b = e.target.closest && e.target.closest("button");
  if (!b) return;
  if (b.id === "appearClose") { openAppearance(false, true); return; }
  if (b.id === "appearHint") { appearHint(b.getAttribute("aria-expanded") !== "true"); return; }
  if (b.id === "thLight" || b.id === "thDark") setTheme(b.id === "thDark" ? "dark" : "light", true);
  else if (b.id === "icColour" || b.id === "icMono") setIcons(b.id === "icMono" ? "mono" : "colour", true);
  else return;
  appearanceChanged();
});
document.addEventListener("click", function () { if (!$("appearPop").hidden) openAppearance(false); });
document.addEventListener("keydown", function (e) {
  if (e.key === "Escape" && !$("appearHintText").hidden) { e.stopImmediatePropagation(); appearHint(false); $("appearHint").focus(); return; }
  if (e.key === "Escape" && !$("appearPop").hidden) { e.stopImmediatePropagation(); openAppearance(false, true); }
}, true);

/* Health counts its errors and AI readiness shows its score in the sidebar, for what the scope keeps. */
function syncNavCount(id, text) {
  var el = $(id);
  el.textContent = text || "";
  el.hidden = !text;
}

document.querySelectorAll(".rail button[data-tab]").forEach(function (b) {
  b.addEventListener("click", function () { switchTab(b.dataset.tab); });
});
var VIEW_TITLE = {ws: "Workspace", graph: "Lineage", model: "Model", report: "Reports", health: "Health",
                  ai: "AI readiness", sum: "Summary"};
function switchTab(name) {
  document.querySelectorAll(".rail button[data-tab]").forEach(function (b) {
    var on = b.dataset.tab === name;
    b.classList.toggle("on", on);
    if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
  $("viewTitle").textContent = VIEW_TITLE[name] || "";
  document.querySelectorAll(".tab").forEach(function (t) {
    t.classList.toggle("on", t.id === "tab-" + name);
  });
  var onGraph = name === "graph", onModel = name === "model", onRep = name === "report";
  var onRules = name === "health" || name === "ai", onSum = name === "sum";
  var ws = !!D.meta.workspace;
  var onWs = name === "ws";
  var canClean = onRep && typeof cleanAvailable === "function" && cleanAvailable();
  $("toolbar").hidden = !(onGraph || onModel || onWs || onRules || (ws && onRep) || canClean || !!D.meta.filter || (onRep && D.pages.length));
  if (typeof syncCleanBtn === "function") syncCleanBtn(onRep);
  $("scopeBox").hidden = !(ws && (onGraph || onWs || onModel || onRules || onRep));
  $("wsTypes").hidden = !onWs;
  $("types").hidden = !onGraph;
  $("viewBox").hidden = !onGraph;
  $("mdViewBox").hidden = !onModel;
  $("mdSortBox").hidden = !onModel || state.mdMode === "diagram";
  $("rpViewBox").hidden = !onRep || !D.pages.length;
  $("mdModeSeg").hidden = !onModel;
  $("hvViewBox").hidden = $("ruleModeSeg").hidden = !onRules;
  if (onRules) { buildHealth(); buildAI(); }
  if (onSum) buildSummary();
  if (name === "ws" && typeof wsFitText === "function") wsFitText();
  if (typeof syncFilterBar === "function") syncFilterBar();
  $("mdTypes").hidden = !onModel || state.mdMode === "diagram";
  $("densitySeg").hidden = onModel || onRep || onRules || onSum;
  if (typeof graphOnShow === "function") graphOnShow();
  // Cards drawn while their view was hidden could not be measured: trim them now.
  if (typeof fitCardLines === "function") {
    if (onGraph) fitCardLines($("svg"));
    if (onRep) $("reportDoc").querySelectorAll("section").forEach(function (sec) { fitCardLines(sec); });
  }
  if (name === "report" && typeof sizePreviewActions === "function") sizePreviewActions();
  // this view may have missed a search while it was closed
  if (typeof catchUpSearch === "function") catchUpSearch(name);
  if (typeof updateSearchUi === "function") updateSearchUi();
}

