/* ---------- Settings (the design system's Settings, 30 Dec; after Cal.com's settings) ----------
   A view of its own: an overview of tiles, then a page each for Appearance, Row actions and the Lineage,
   Model and Reports views. It opens from Settings under Summary in the sidebar, or from a view's gear, which
   opens that view's page. While it is open the sidebar is its nav (on wide screens), with "Back to" the view
   it came from. Every change applies at once and is saved in this browser: there is no Save button. */
var SET_PAGES = {
  overview: ["Settings", "How this report looks, and what each view shows."],
  appearance: ["Appearance", "How this report looks in this browser."],
  rows: ["Row actions", "When the buttons on a row show."],
  lineage: ["Lineage", "What the Lineage map shows. Workspace runs use the same settings."],
  model: ["Model", "What the Model view lists."],
  reports: ["Reports", "What the Reports view draws on each page."]
};
/* The page a view's gear opens. */
var SET_FOR_VIEW = {graph: "lineage", model: "model", report: "reports", health: "rows", ai: "rows"};
var setState = {page: "overview", from: "graph"};
function settingsOpen() { return openTab() === "set"; }
function showSettingsPage(page) {
  if (!SET_PAGES[page]) page = "overview";
  setState.page = page;
  document.querySelectorAll("#tab-set .setpage").forEach(function (p) { p.hidden = p.getAttribute("data-page") !== page; });
  $("viewTitle").textContent = SET_PAGES[page][0];
  $("viewDesc").textContent = SET_PAGES[page][1];
  $("setBack").hidden = page === "overview";
  document.querySelectorAll("#setNav [data-set]").forEach(function (b) {
    var on = b.getAttribute("data-set") === page;
    b.classList.toggle("on", on);
    if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
  var scroll = document.querySelector("#tab-set .tb-settings");
  if (scroll) scroll.scrollTop = 0;
}
function openSettings(page) {
  if (!settingsOpen()) setState.from = openTab() || "graph";
  switchTab("set");
  $("setBackName").textContent = "Back to " + (VIEW_TITLE[setState.from] || "Lineage");
  document.querySelector(".rail").classList.add("setting");
  $("setNav").hidden = false;
  $("setOpen").classList.add("on");
  $("setOpen").setAttribute("aria-current", "page");
  document.querySelector(".tb-main").classList.add("set-open");
  showSettingsPage(page);
}
function closeSettings(to) {
  document.querySelector(".rail").classList.remove("setting");
  $("setNav").hidden = true;
  $("setOpen").classList.remove("on");
  $("setOpen").removeAttribute("aria-current");
  document.querySelector(".tb-main").classList.remove("set-open");
  $("setBack").hidden = true;
  switchTab(to || setState.from || "graph");
}
/* Leaving Settings by a view in the sidebar (the rail on narrow screens) puts the sidebar back. */
document.querySelectorAll(".rail button[data-tab]").forEach(function (b) {
  b.addEventListener("click", function () {
    if ($("setNav").hidden) return;
    document.querySelector(".rail").classList.remove("setting");
    $("setNav").hidden = true;
    $("setOpen").classList.remove("on");
    $("setOpen").removeAttribute("aria-current");
    document.querySelector(".tb-main").classList.remove("set-open");
    $("setBack").hidden = true;
  }, true);
});
$("setOpen").addEventListener("click", function () { openSettings("overview"); });
$("setBtn").addEventListener("click", function () { openSettings(SET_FOR_VIEW[openTab()] || "overview"); });
$("setBackTo").addEventListener("click", function () { closeSettings(); });
$("setBack").addEventListener("click", function () { showSettingsPage("overview"); });
document.querySelectorAll("#setNav [data-set], #tab-set [data-set]").forEach(function (b) {
  b.addEventListener("click", function () { showSettingsPage(b.getAttribute("data-set")); });
});
/* Appearance: the theme (System follows the computer) and the icons. */
document.querySelectorAll('input[name="setTheme"]').forEach(function (r) {
  r.addEventListener("change", function () {
    if (!r.checked) return;
    setTheme(r.value === "system" ? null : r.value, true);
    appearanceChanged();
  });
});
document.querySelectorAll('input[name="setIcons"]').forEach(function (r) {
  r.addEventListener("change", function () {
    if (!r.checked) return;
    setIcons(r.value, true);
    appearanceChanged();
  });
});
syncAppearance();
/* The switches: each view's own handler applies the change; this keeps it for the next report too. */
var SET_SAVE = {optAuto: "hideAuto", optUnused: "hideUnused", optHidden: "hideHidden", optHome: "showHome",
                mdShowAuto: "mdShowAuto", mdShowRel: "mdShowRel", mdShowRoles: "mdShowRoles",
                mdHoverActions: "rowHover", rpOther: "rpOther"};
Object.keys(SET_SAVE).forEach(function (id) {
  $(id).addEventListener("change", function (e) { saveSetting(SET_SAVE[id], e.target.checked); });
});
