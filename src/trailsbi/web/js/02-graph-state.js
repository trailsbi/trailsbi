/* ---------- graph state ---------- */
var DENSITY_KEY = "trailsbi.cardDensity";
/* Settings (the design system's Settings, 30 Dec): what each view shows is saved in this browser, one object
   under SETTINGS_KEY, and applies to every report opened here. A setting nobody changed keeps its default. */
var SETTINGS_KEY = "trailsbi.settings";
var SAVED_SETTINGS = (function () {
  try { var o = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}"); return o && typeof o === "object" ? o : {}; }
  catch (e) { return {}; }
})();
function savedSetting(key, fallback) { return typeof SAVED_SETTINGS[key] === "boolean" ? SAVED_SETTINGS[key] : fallback; }
function saveSetting(key, value) {
  SAVED_SETTINGS[key] = !!value;
  try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(SAVED_SETTINGS)); } catch (e) { /* not kept */ }
}
var state = {types: new Set(),          // filled by applyTypePick() below
             hideUnused: savedSetting("hideUnused", false), hideAuto: savedSetting("hideAuto", true),
             hideHidden: savedSetting("hideHidden", false), showHome: savedSetting("showHome", false),
             dense: (function () {
               try { return localStorage.getItem(DENSITY_KEY) === "detailed" ? "detailed" : "compact"; }
               catch (e) { return "compact"; }
             })(),
             focus: null, zoom: 1, query: "", hitIdx: -1, scopeFind: ""};
if (state.showHome) wireEdges(true);

/* ----- scope: the semantic models and reports every view shows -----
   A folder of several reports and models opens on all of them, or on the
   busiest model when the whole folder is too big to draw at once. Since the view headers of 1 Jan 2027 every
   run has Scope, a single model's run too: one model can have several reports. */
var WORKSPACE = !!D.meta.workspace;
var REPORT_BY_KEY = new Map((D.meta.reports || []).map(function (r) { return [r.key, r]; }));
(function () {
  var sc = D.meta.scope || {};
  state.scopeModels = new Set(sc.models || (D.meta.models || []).map(function (m) { return m.key; }));
  state.scopeReports = new Set(sc.reports || (D.meta.reports || []).map(function (r) { return r.key; }));
})();
function scopeIsAll() {
  return state.scopeModels.size >= (D.meta.models || []).length && state.scopeReports.size >= (D.meta.reports || []).length;
}
function someIn(keys, set) { return keys.some(function (k) { return set.has(k); }); }
/* Fields read from a published model belong to the reports that use it. */
function extInScope(label) {
  return (D.meta.reports || []).some(function (r) { return !r.model && r.external === label && state.scopeReports.has(r.key); });
}
function inScope(n) {
  if (!n) return true;
  if (n.rkey) return state.scopeReports.has(n.rkey);
  if (n.mkey) return state.scopeModels.has(n.mkey);
  if (n.mkeys && n.mkeys.length) return someIn(n.mkeys, state.scopeModels);
  if (n.rkeys && n.rkeys.length) return someIn(n.rkeys, state.scopeReports);
  if (n.extmodel) return extInScope(n.extmodel);
  return true;
}
/* A Health or AI Readiness finding: kept when what it points at is in scope. */
function scopeKeepsItem(it) {
  if (scopeIsAll()) return true;
  if (it.id && byId.has(it.id)) return inScope(byId.get(it.id));
  if (it.rkey) return state.scopeReports.has(it.rkey);
  if (it.mkey) return state.scopeModels.has(it.mkey);
  return true;
}
/* Bring an item's semantic model and report into scope, so a link to it can open. */
function addToScope(n) {
  if (n.rkey) {
    state.scopeReports.add(n.rkey);
    var r = REPORT_BY_KEY.get(n.rkey);
    if (r && r.model) state.scopeModels.add(r.model);
  }
  if (n.mkey) state.scopeModels.add(n.mkey);
  (n.mkeys || []).forEach(function (k) { state.scopeModels.add(k); });
  (n.rkeys || []).forEach(function (k) { state.scopeReports.add(k); });
  if (n.extmodel) (D.meta.reports || []).forEach(function (r) {
    if (!r.model && r.external === n.extmodel) state.scopeReports.add(r.key);
  });
  if (typeof scopeChanged === "function") scopeChanged(true);
}

function ownerName(n) { return n.model || n.extmodel || ""; }
var FILTERS = [
  {k: "parameter", label: "Parameters", icon: "parameter"},
  {k: "query", label: "Queries", icon: "query"},
  {k: "source", label: "Data sources", icon: "db"},
  {k: "table", label: "Tables", icon: "table"},
  {k: "column", label: "Columns", icon: "column"},
  {k: "measure", label: "Measures", icon: "measure"},
  {k: "calcgroup", label: "Calculation groups", icon: "calcgroup"},
  {k: "visual", label: "Visuals", icon: "v_column"},
  {k: "page", label: "Pages", icon: "page"}
].filter(function (f) {                 // calculation groups only when the project has some
  return f.k !== "calcgroup" || D.nodes.some(function (n) { return n.type === "calcgroup"; });
});
function filterKey(n) {
  if (n.type === "query" && n.sub === "parameter") return "parameter";
  return n.type === "calcitem" ? "calcgroup" : n.type;
}
function isVisible(n) {
  if (!state.types.has(filterKey(n))) return false;
  if (!inScope(n)) return false;
  if (state.hideAuto && n.auto) return false;
  if (state.hideHidden && n.hidden) return false;
  if (state.hideUnused && n.type === "column" && n.sub === "data" &&
      OUT.get(n.id).length === 0) return false;
  return true;
}

/* Card sizes, as the Cards board draws them (26 Dec 2026): 200px wide, 34px high when compact and 82px when
   detailed, 10px apart (14px detailed), with 60px between columns. */
var NODE_W = 200, NODE_TOP = 54, NODE_FOOT = 28, NODE_H = NODE_TOP + NODE_FOOT, GAP = 14, COL_GAP = 60, TOP = 50, PAD = 24;
var CARD_TEXT_X = 37;
var CARD_R = 10;
/* The card's outline, rounded at every corner. */
function cardOutline(h) {
  var w = NODE_W, r = CARD_R;
  return "M" + r + ",0H" + (w - r) + "A" + r + "," + r + " 0 0 1 " + w + "," + r +
         "V" + (h - r) + "A" + r + "," + r + " 0 0 1 " + (w - r) + "," + h +
         "H" + r + "A" + r + "," + r + " 0 0 1 0," + (h - r) + "V" + r + "A" + r + "," + r + " 0 0 1 " + r + ",0Z";
}
var CARD_PATH = cardOutline(NODE_H);
/* Card density: compact is one line with the icon; detailed adds the second
   line and the third row of counts. */
function applyDensity() {
  var compact = state.dense === "compact";
  NODE_TOP = compact ? 34 : 54;
  NODE_FOOT = compact ? 0 : 28;
  NODE_H = NODE_TOP + NODE_FOOT;
  GAP = compact ? 10 : 14;
  CARD_PATH = cardOutline(NODE_H);
}

