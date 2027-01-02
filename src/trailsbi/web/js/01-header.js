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

/* Appearance: Theme (Light, Dark) and Icons (Color, Mono), in a popover from the app bar. The theme follows
   the system's light or dark setting until one is picked; both choices are remembered. Views that draw on a
   canvas read the colours when they draw, so they redraw through appearanceChanged. */
var THEME_KEY = "trailsbi.theme", ICONS_KEY = "trailsbi.icons";
var appearanceHooks = [];
function appearanceChanged() { appearanceHooks.forEach(function (f) { f(); }); }
function systemDark() { return !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches); }
function themeNow() { return document.documentElement.getAttribute("data-theme") || (systemDark() ? "dark" : "light"); }
function iconsNow() { return document.documentElement.getAttribute("data-icons") === "mono" ? "mono" : "colour"; }
/* Settings > Appearance holds the choices (System, Light or Dark; Color or Mono): its radios follow them. */
function syncAppearance() {
  var t = document.documentElement.getAttribute("data-theme") || "system", mono = iconsNow() === "mono";
  document.querySelectorAll('input[name="setTheme"]').forEach(function (r) { r.checked = r.value === t; });
  document.querySelectorAll('input[name="setIcons"]').forEach(function (r) { r.checked = r.value === (mono ? "mono" : "colour"); });
}
function remember(key, value) {
  try { if (value) localStorage.setItem(key, value); else localStorage.removeItem(key); } catch (e) {}
}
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
/* When the sidebar shows icons only, About moves to its foot, below Settings; on wider screens it goes back to
   the app bar. Appearance is in Settings (30 Dec), which the sidebar opens. */
(function () {
  var foot = $("railFoot"), end = document.querySelector(".tb-appbar__end");
  if (!foot || !end || !window.matchMedia) return;
  var about = $("aboutBtn");
  var mq = window.matchMedia("(max-width: 860px)");
  function place() {
    var rail = mq.matches;
    (rail ? foot : end).appendChild(about);
    foot.hidden = !rail;
  }
  place();
  if (mq.addEventListener) mq.addEventListener("change", place); else if (mq.addListener) mq.addListener(place);
})();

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
                  ai: "AI readiness", sum: "Summary", set: "Settings"};
/* Each view opens with its name and one gray line saying what it is for (the design system's tb-viewhead). */
var VIEW_DESC = {
  graph: "Where each number comes from, and everything that uses it.",
  model: "The tables, columns, measures and relationships in the semantic model.",
  report: "Every page and visual, and the fields each one uses.",
  health: "Rule checks on the model, to fix before you publish.",
  ai: "How well Copilot and AI agents can read this model.",
  sum: "What this project holds, and what needs a look.",
  ws: "Every model and report in the folder, and which reports use which model.",
  set: "How this report looks, and what each view shows."
};
function switchTab(name) {
  document.querySelectorAll(".rail button[data-tab]").forEach(function (b) {
    var on = b.dataset.tab === name;
    b.classList.toggle("on", on);
    if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
  $("viewTitle").textContent = VIEW_TITLE[name] || "";
  $("viewDesc").textContent = VIEW_DESC[name] || "";
  document.querySelectorAll(".tab").forEach(function (t) {
    t.classList.toggle("on", t.id === "tab-" + name);
  });
  var onGraph = name === "graph", onModel = name === "model", onRep = name === "report";
  var onRules = name === "health" || name === "ai", onSum = name === "sum";
  var ws = !!D.meta.workspace;
  var onWs = name === "ws";
  var canClean = onRep && typeof cleanAvailable === "function" && cleanAvailable();
  // View headers (approved 1 Jan 2027): the actions sit in the title row; Scope is in the sidebar on every run.
  $("toolbar").hidden = name === "set";
  if (typeof syncCleanBtn === "function") syncCleanBtn(onRep);
  $("scopeBox").hidden = name === "set";
  $("sumActs").hidden = !onSum;
  $("wsTypes").hidden = !onWs;
  $("types").hidden = !onGraph;
  $("mdSortBox").hidden = !onModel || state.mdMode === "diagram";
  // View options opens this view's Settings page (the design system's Settings): Summary has none.
  $("setBtn").hidden = !(onGraph || onModel || onRules || (onRep && D.pages.length));
  if (typeof SET_FOR_VIEW !== "undefined" && SET_FOR_VIEW[name]) {
    var setTip = "View options, opens " + SET_PAGES[SET_FOR_VIEW[name]][0] + " in Settings";
    $("setBtn").title = setTip;
    $("setBtn").setAttribute("aria-label", setTip);
  }
  $("mdModeSeg").hidden = !onModel;
  $("ruleModeSeg").hidden = !onRules;
  if (onRules) { buildHealth(); buildAI(); }
  if (onSum) buildSummary();
  if (name === "ws" && typeof wsFitText === "function") wsFitText();
  if (typeof syncFilterBar === "function") syncFilterBar();
  $("mdTypes").hidden = !onModel || state.mdMode === "diagram";
  if (typeof syncFilters === "function") syncFilters();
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

