/* ---------- cleanup: mark reports, pages and visuals, save a --filter file ----------
   Cleanup turns the Reports view into a place to mark what is real and what is
   test work. "Leave out marked" leaves the marked items out; "Keep only marked"
   keeps them and leaves out everything else. The marks only live in the page:
   Save filters downloads them, and the next `trailsbi ... --filter FILE` run
   analyses what is left. Items are named the way the file names them: report
   names, page display names and visual labels.
   The page loads this file before 14-filter.js, so FILTER is read only inside
   functions, never at load. */
var CLEAN = {on: false, mode: "exclude", marks: new Set(), loaded: false, open: new Set(), shut: new Set(), find: ""};
var CSEP = "␟";
var CLEAN_IDX = {inR: new Set(), inP: new Set()};
var CLEAN_CAT = null;
/* The scope the page opened on: Cleanup's Save writes a scope only once Scope has
   been changed, so marking two test pages never narrows the next build. */
function cleanScopeSig() {
  if (!WORKSPACE) return "";
  var m = [], r = [];
  state.scopeModels.forEach(function (k) { m.push(k); });
  state.scopeReports.forEach(function (k) { r.push(k); });
  return m.sort().join("\n") + "\u0000" + r.sort().join("\n");
}
var CLEAN_SCOPE_START = cleanScopeSig();

function cleanKey(kind, rkey, page, visual) {
  return [kind, rkey].concat(kind === "r" ? [] : kind === "p" ? [page] : [page, visual]).join(CSEP);
}
/* The checkbox beside a report, page or visual; cleanPaint() sets its state. A marked box shows
   a red cross under "Leave out marked" and a green tick under "Keep only marked". */
function cleanMark(kind, rkey, page, visual) {
  var what = kind === "r" ? "report" : kind === "p" ? "page " + page : visual;
  return h("button", {"class": "cmark" + (kind === "r" ? " cmark-r" : ""), type: "button",
                      "data-mk": cleanKey(kind, rkey, page, visual), "aria-pressed": "false", "aria-label": "Mark " + what}, [
    // The Cleanup boards (2 Jan 2027): a report's mark and a visual's, at its row's right end, read "Leave"
    // (or "Keep") then the box; a page's is the box alone.
    kind !== "p" ? h("span", {"class": "cm-l"}) : null,
    h("span", {"class": "cm-box", "aria-hidden": "true"}, [icon("ui_check", 12, "cm-tick"), icon("ui_close", 12, "cm-cross")])
  ]);
}
/* The same checkbox on a visual's box in the page layout, drawn in page units and sized to real
   pixels like the layout's other corner actions. A click on the box marks the visual. */
function cleanMarkSvg(b) {
  return sg("g", {"class": "pv-cmark", "aria-hidden": "true", transform: "translate(" + (b.x + b.w) + "," + b.y + ")"},
    sg("g", {"class": "fit"}, [
      sg("rect", {"class": "cm-bg", x: -21, y: 5, width: 16, height: 16, rx: 4}),
      sg("path", {"class": "cm-tick", d: "M-17.2 13.4l2.8 2.8 5.6-6"}),
      sg("path", {"class": "cm-cross", d: "M-16.5 9.5l7 7M-9.5 9.5l-7 7"})
    ]));
}
function cleanOutLabel(b) {
  return sg("g", {"class": "pv-outl", transform: "translate(" + b.x + "," + (b.y + b.h) + ")"},
    sg("g", {"class": "fit"}, sg("text", {x: 6, y: -6, "font-size": 10.5}, "Left out")));
}
function cleanAvailable() {
  return typeof CAN_DOWNLOAD !== "undefined" && CAN_DOWNLOAD && cleanCatalog().length > 0;
}

/* Every report, page and visual the page knows of: what was analysed, plus what
   the current filter left out. [{key, name, model, external, gone, pages: [{name,
   gone, visuals: [{label, gone, type}]}]}] */
function cleanCatalog() {
  if (CLEAN_CAT) return CLEAN_CAT;
  var cat = [], byKey = {};
  function addReport(key, name, model, external, gone) {
    if (byKey[key]) return byKey[key];
    var r = {key: key, name: name, model: model || null, external: external || null, gone: gone, pages: []};
    byKey[key] = r;
    cat.push(r);
    return r;
  }
  function addVisual(page, label, gone, type) {
    if (!page.visuals.some(function (v) { return v.label === label; })) page.visuals.push({label: label, gone: gone, type: type || ""});
  }
  REPORTS.forEach(function (r) { addReport(r.key, r.name, r.model, r.external, false); });
  D.pages.forEach(function (p) {
    var r = byKey[p.rkey || ""] || addReport(p.rkey || "", D.meta.name, null, null, false);
    var page = {name: p.name, gone: false, visuals: []};
    (p.layout || []).forEach(function (b) { addVisual(page, b.label, false, b.type); });
    r.pages.push(page);
  });
  var flt = typeof FILTER !== "undefined" ? FILTER : null;
  if (flt) flt.out.forEach(function (o) {
    var r = addReport(o.key, o.name, o.model, o.external, o.whole);
    o.pages.forEach(function (op) {
      var page = null;
      r.pages.forEach(function (p) { if (p.name === op.name) page = p; });
      if (!page) { page = {name: op.name, gone: op.whole, visuals: []}; r.pages.push(page); }
      op.visuals.forEach(function (v) { addVisual(page, v.label, true, v.type); });
    });
  });
  cat.sort(function (a, b) { return a.name.localeCompare(b.name); });
  CLEAN_CAT = cat;
  return cat;
}
function cleanReport(rkey) {
  var cat = cleanCatalog();
  for (var i = 0; i < cat.length; i++) if (cat[i].key === rkey) return cat[i];
  return null;
}
/* Which reports and pages hold marks further down (for "keep only marked"). */
function cleanIndex() {
  CLEAN_IDX = {inR: new Set(), inP: new Set()};
  CLEAN.marks.forEach(function (k) {
    var p = k.split(CSEP);
    if (p[0] !== "r") CLEAN_IDX.inR.add(p[1]);
    if (p[0] === "v") CLEAN_IDX.inP.add(p[1] + CSEP + p[2]);
  });
}
/* Marked through its report or page, so it can't be toggled on its own. */
function cleanInherited(key) {
  var p = key.split(CSEP);
  if (p[0] === "r") return false;
  if (CLEAN.marks.has(cleanKey("r", p[1]))) return true;
  return p[0] === "v" && CLEAN.marks.has(cleanKey("p", p[1], p[2]));
}
/* Whether the current marks leave this report, page or visual out. */
function cleanLeftOut(kind, rkey, page, visual) {
  var m = CLEAN.marks, R = m.has(cleanKey("r", rkey));
  if (CLEAN.mode === "include") {
    if (kind === "r") return !(R || CLEAN_IDX.inR.has(rkey));
    var P = R || m.has(cleanKey("p", rkey, page));
    if (kind === "p") return !(P || CLEAN_IDX.inP.has(rkey + CSEP + page));
    return !(P || m.has(cleanKey("v", rkey, page, visual)));
  }
  if (kind === "r") {
    if (R) return true;
    var r = cleanReport(rkey);                // a report with every page left out goes too
    return !!r && r.pages.length > 0 && r.pages.every(function (p) { return m.has(cleanKey("p", rkey, p.name)); });
  }
  if (R || m.has(cleanKey("p", rkey, page))) return true;
  return kind === "v" && m.has(cleanKey("v", rkey, page, visual));
}
/* The page built with a filter opens cleanup on that filter: the items it left
   out (or kept), in its mode. Rules are expanded through what they matched, so
   wildcards become the names they stood for. */
function cleanLoadFilter() {
  if (typeof FILTER === "undefined" || !FILTER) return;
  CLEAN.mode = FILTER.mode === "include" ? "include" : "exclude";
  CLEAN.marks.clear();
  if (CLEAN.mode === "exclude") {
    FILTER.out.forEach(function (o) {
      if (o.whole) { CLEAN.marks.add(cleanKey("r", o.key)); return; }
      o.pages.forEach(function (p) {
        if (p.whole) CLEAN.marks.add(cleanKey("p", o.key, p.name));
        else p.visuals.forEach(function (v) { CLEAN.marks.add(cleanKey("v", o.key, p.name, v.label)); });
      });
    });
    return;
  }
  cleanCatalog().forEach(function (r) {
    if (r.gone) return;
    if (!filterOutFor(r.key)) { CLEAN.marks.add(cleanKey("r", r.key)); return; }
    r.pages.forEach(function (p) {
      if (p.gone) return;
      var lost = p.visuals.some(function (v) { return v.gone; });
      if (!lost) { CLEAN.marks.add(cleanKey("p", r.key, p.name)); return; }
      p.visuals.forEach(function (v) { if (!v.gone) CLEAN.marks.add(cleanKey("v", r.key, p.name, v.label)); });
    });
  });
}

/* What Save writes: the Scope (workspace pages) and the marks, in the shape
   `trailsbi --filter` reads. Each mark is written in its shortest form.
   `withScope`: true always writes the scope (Scope's Save Scope); false writes it
   only when Scope was changed since the page opened (Cleanup's Save). */
function fileJson(withScope) {
  var o = {};
  if (!CLEAN.loaded) { cleanLoadFilter(); CLEAN.loaded = true; }   // the build's filter, even unopened
  if (WORKSPACE && (withScope || cleanScopeSig() !== CLEAN_SCOPE_START)) {
    var keep = function (list, set) {
      return list.filter(function (x) { return set.has(x.key); }).map(function (x) { return x.key; });
    };
    var reports = keep(REPORTS, state.scopeReports);
    /* Reports the filter left out whole are not in REPORTS, but they were built:
       keep them in the scope, so their rules still match and unmarking brings them back. */
    if (typeof FILTER !== "undefined" && FILTER) FILTER.out.forEach(function (r) {
      if (r.whole && (!r.model || state.scopeModels.has(r.model)) && reports.indexOf(r.key) < 0) reports.push(r.key);
    });
    o.scope = {models: keep(MODELS, state.scopeModels), reports: reports};
  }
  if (CLEAN.marks.size) {
    var body = {reports: [], pages: {}, visuals: {}}, names = {};
    cleanCatalog().forEach(function (r) { names[r.key] = r.name; });
    var keys = [];
    CLEAN.marks.forEach(function (k) { keys.push(k); });
    keys.sort().forEach(function (k) {
      if (cleanInherited(k)) return;
      var p = k.split(CSEP), rn = names[p[1]];
      if (rn === undefined) return;
      if (p[0] === "r") body.reports.push(rn);
      else if (p[0] === "p") (body.pages[rn] = body.pages[rn] || []).push(p[2]);
      else {
        var pv = body.visuals[rn] = body.visuals[rn] || {};
        (pv[p[2]] = pv[p[2]] || []).push(p[3]);
      }
    });
    var rules = {};
    if (body.reports.length) rules.reports = body.reports;
    if (Object.keys(body.pages).length) rules.pages = body.pages;
    if (Object.keys(body.visuals).length) rules.visuals = body.visuals;
    o.filter = {};
    o.filter[CLEAN.mode] = rules;
  }
  return JSON.stringify(o, null, 2) + "\n";
}
function cleanFileName() {
  return (D.meta.name || "page").replace(/[\\/:*?"<>|]+/g, "-") + " filter.json";
}
function cleanCommand(name) {
  return "trailsbi \"<project folder>\" --filter \"" + name + "\"";
}
function cleanCanSave() {
  return CLEAN.marks.size > 0 || (WORKSPACE && CLEAN.mode === "exclude");
}
function cleanSave() {
  if (!cleanCanSave()) return;
  var name = cleanFileName();
  dxDownload(name, new Blob([fileJson(false)], {type: "application/json"}));
  var wild = typeof FILTER !== "undefined" && FILTER && FILTER.rules.some(function (r) {
    return /[*?]/.test(r.report + r.page + r.visual);
  });
  showCleanSaved(name, wild);
}
/* After a save: the command to build with the file stays in view, with a Copy button. */
function showCleanSaved(name, wild) {
  var cmd = cleanCommand(name), box = $("cleanSaved");
  fill(box, [
    h("span", null, "Saved " + name + ". Build with it:"),
    h("code", {"class": "cs-cmd"}, cmd),
    h("button", {"class": "tbtn cs-copy", type: "button", title: "Copy the command"}, [icon("ui_copy", 14), h("span", null, "Copy")]),
    h("button", {"class": "ab-x cs-x", type: "button", "aria-label": "Dismiss"}, "\u00d7"),
    h("p", {"class": "muted"}, "Put your project or workspace folder in place of <project folder>, and add any -m, -r or -w you built with." +
      (wild ? " Wildcards from the earlier file were replaced by the names they matched." : ""))
  ]);
  box.hidden = false;
}
function copyCleanCommand() {
  var text = $("cleanSaved").querySelector(".cs-cmd").textContent, b = $("cleanSaved").querySelector(".cs-copy");
  var done = function () { fill(b, [icon("ui_check", 14), h("span", null, "Copied")]); };
  var fallback = function () {
    if (typeof copyWithTextarea === "function" && copyWithTextarea(text)) { done(); return; }
    toast("Copying is blocked here: select the command and press Ctrl+C (⌘C on a Mac).");
  };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback);
  else fallback();
}

/* ---------- drawing ---------- */
function cleanMarkText(on) {
  if (CLEAN.mode === "include") return on ? "Kept" : "Keep";
  return on ? "Left out" : "Leave out";
}
function cleanPaint() {
  var doc = $("reportDoc");
  doc.classList.toggle("cleaning", CLEAN.on);
  doc.classList.toggle("c-in", CLEAN.mode === "include");
  $("cleanBar").classList.toggle("c-in", CLEAN.mode === "include");
  $("cleanPop").classList.toggle("c-in", CLEAN.mode === "include");   // List view's boxes follow the mode too
  $("cleanPopEx").setAttribute("aria-pressed", String(CLEAN.mode === "exclude"));
  $("cleanPopIn").setAttribute("aria-pressed", String(CLEAN.mode === "include"));
  if ($("cleanPop").open) cleanTree();                                // a switch inverts the marks it shows
  if (!CLEAN.on) return;
  cleanIndex();
  $("cleanModeEx").setAttribute("aria-pressed", String(CLEAN.mode === "exclude"));
  $("cleanModeIn").setAttribute("aria-pressed", String(CLEAN.mode === "include"));
  doc.querySelectorAll(".cmark").forEach(function (b) {
    var k = b.getAttribute("data-mk"), inh = cleanInherited(k), on = inh || CLEAN.marks.has(k);
    b.setAttribute("aria-pressed", String(on));
    b.classList.toggle("inherited", inh);
    b.disabled = inh;
    var l = b.querySelector(".cm-l");
    if (l) l.textContent = CLEAN.mode === "include" ? "Keep" : "Leave";   // the design system's report mark
    b.title = inh ? "Marked with its " + (k.charAt(0) === "p" ? "report" : "report or page") : cleanMarkText(on);
  });
  doc.querySelectorAll("section.rep[data-rkey]").forEach(function (sec) {
    var rk = sec.getAttribute("data-rkey");
    sec.classList.toggle("is-out", cleanLeftOut("r", rk));
    sec.querySelectorAll(".pcard[data-cpage]").forEach(function (c) {
      c.classList.toggle("is-out", cleanLeftOut("p", rk, c.getAttribute("data-cpage")));
    });
    sec.querySelectorAll("[data-cvis]").forEach(function (el) {
      var holder = el.closest("[data-cpn]");
      if (!holder) return;
      var vk = cleanKey("v", rk, holder.getAttribute("data-cpn"), el.getAttribute("data-cvis"));
      el.classList.toggle("is-out", cleanLeftOut("v", rk, holder.getAttribute("data-cpn"), el.getAttribute("data-cvis")));
      if (el.classList.contains("pv-box")) el.classList.toggle("is-marked", cleanInherited(vk) || CLEAN.marks.has(vk));
    });
  });
  // One count that follows the switch (the design system, 1 Jan 2027): Leave marked says what is left out
  // ("2 visuals left out"), Keep marked what is kept ("4 visuals and 2 pages kept"), by what was marked.
  var n = CLEAN.marks.size, by = {v: 0, p: 0, r: 0};
  CLEAN.marks.forEach(function (k) { if (by[k.charAt(0)] !== undefined) by[k.charAt(0)]++; });
  var bits = [["v", "visual", "visuals"], ["p", "page", "pages"], ["r", "report", "reports"]]
    .filter(function (x) { return by[x[0]]; }).map(function (x) { return plural(by[x[0]], x[1], x[2]); });
  var said = bits.length > 1 ? bits.slice(0, -1).join(", ") + " and " + bits[bits.length - 1] : bits[0];
  $("cleanCount").textContent = !n
    ? (CLEAN.mode === "include" ? "Mark the reports, pages or visuals to keep." : "Mark the reports, pages or visuals to leave out.")
    : said + (CLEAN.mode === "include" ? " kept" : " left out");
  $("cleanSave").disabled = !cleanCanSave();
  $("cleanClear").disabled = !n;
  if ($("cleanPop").open) cleanTree();
}
function cleanToggle(key) {
  if (!key || cleanInherited(key)) return;
  if (CLEAN.marks.has(key)) CLEAN.marks.delete(key); else CLEAN.marks.add(key);
  cleanPaint();
}
function setCleanup(on) {
  if (on && !CLEAN.loaded) { cleanLoadFilter(); CLEAN.loaded = true; }
  if (!on) {                                    // a left-out page can't stay open once it is hidden again
    $("reportDoc").querySelectorAll(".pwrap.gone .pcard.on").forEach(function (c) {
      showPage(c.closest("section.rep").getAttribute("data-rkey"), null, false);
    });
  }
  CLEAN.on = !!on;
  $("cleanBar").hidden = !CLEAN.on;
  if (!CLEAN.on) $("cleanSaved").hidden = true;
  $("cleanBtn").setAttribute("aria-pressed", String(CLEAN.on));
  $("cleanBtn").classList.toggle("on", CLEAN.on);
  cleanPaint();
  if (typeof sizePreviewActions === "function") sizePreviewActions();
}
function syncCleanBtn(onReports) {
  var b = $("cleanBtn");
  b.hidden = !(onReports && cleanAvailable());
  if (!b.firstChild) addKids(b, [icon("ui_cleanup", 15), h("span", {"class": "vlabel"}, "Cleanup")]);
  b.setAttribute("aria-label", "Cleanup");
}

/* ---------- the List: reports > pages > visuals ---------- */
function cleanTree() {
  var q = CLEAN.find.trim().toLowerCase();
  function hit(s) { return !q || String(s).toLowerCase().indexOf(q) >= 0; }
  function row(depth, kind, rk, page, visual, label, side, twisty) {
    var k = cleanKey(kind, rk, page, visual), inh = cleanInherited(k);
    var out = cleanLeftOut(kind, rk, page, visual);
    return h("div", {"class": "ct-row d" + depth + (out ? " is-out" : "")}, [
      twisty || h("span", {"class": "ct-tw"}),
      h("label", null, [
        h("input", {type: "checkbox", "data-mk": k, checked: inh || CLEAN.marks.has(k), disabled: inh}),
        icon(kind === "r" ? "nav_report" : kind === "p" ? "page" : "v_generic", 14,
             kind === "r" ? "k-report" : kind === "p" ? "t-page" : "t-visual"),
        h("span", {"class": "ct-l"}, label)
      ]),
      side ? h("span", {"class": "ct-side"}, side) : null
    ]);
  }
  var rows = [], shown = 0;
  function reportRows(r) {
    var rHit = hit(r.name), list = [];
    r.pages.forEach(function (p) {
      var pHit = rHit || hit(p.name);
      var vis = p.visuals.filter(function (v) { return pHit || hit(v.label); });
      if (!pHit && !vis.length) return;
      var pk = r.key + CSEP + p.name, open = !!q || CLEAN.open.has(pk);
      var tw = p.visuals.length ? treeToggle("data-open", pk, open, p.name) : null;
      list.push(row(1, "p", r.key, p.name, null, p.name, plural(p.visuals.length, "visual", "visuals"), tw));
      // each visual with its type on the right, as board R06 (2 Jan 2027)
      if (open) vis.forEach(function (v) { list.push(row(2, "v", r.key, p.name, v.label, v.label, v.type || null)); });
    });
    if (!rHit && !list.length) return [];
    shown++;
    var rOpen = !!q || !CLEAN.shut.has(r.key);               // reports start open, pages start closed
    return [row(0, "r", r.key, null, null, r.name, plural(r.pages.length, "page", "pages"),
                r.pages.length ? treeToggle("data-shut", r.key, rOpen, r.name) : null)].concat(rOpen ? list : []);
  }
  var cat = cleanCatalog();
  if (WORKSPACE) {                              // grouped under their semantic models, as Scope does
    var groups = [], byGroup = {};
    cat.forEach(function (r) {
      var m = r.model ? MODEL_BY_KEY.get(r.model) : null;
      var g = m ? m.name : r.external ? r.external + " (published)" : "Other reports";
      if (!byGroup[g]) { byGroup[g] = []; groups.push(g); }
      byGroup[g].push(r);
    });
    groups.forEach(function (g) {
      var body = [];
      byGroup[g].forEach(function (r) { body = body.concat(reportRows(r)); });
      if (body.length) rows.push(h("div", {"class": "ct-group"}, [icon("ws_model", 14, "k-model"), g]), body);
    });
  } else cat.forEach(function (r) { rows = rows.concat(reportRows(r)); });
  fill($("cleanTree"), rows.length ? rows : h("p", {"class": "pop-none"}, "Nothing matches “" + CLEAN.find + "”."));
}
/* Expand and collapse use the design system's chevron (tb-tree__toggle), turned by its aria-expanded. */
function treeToggle(attr, key, open, name) {
  var a = {"class": "ct-tw tb-tree__toggle", type: "button", "aria-expanded": String(open),
           "aria-label": (open ? "Collapse " : "Expand ") + name, title: open ? "Collapse" : "Expand"};
  a[attr] = key;
  return h("button", a, icon("ui_chev", 14, "tb-icon"));
}
function openCleanList() {
  CLEAN.find = "";
  $("cleanFind").value = "";
  // The page on screen opens with its visuals, as board R06: the first report's shown page.
  var slot = document.querySelector("#reportDoc .rep .pv-slot:not([hidden])");
  var sec = slot && slot.closest(".rep");
  if (sec && sec.dataset.rkey) CLEAN.open.add(sec.dataset.rkey + CSEP + slot.dataset.cpn);
  cleanTree();
  var d = $("cleanPop");
  if (d.showModal) d.showModal(); else d.setAttribute("open", "");
  $("cleanFind").focus();
}

/* ---------- wiring ---------- */
fill($("cleanFindIc"), icon("ui_search", 14, "is-muted"));
$("cleanBtn").addEventListener("click", function () { setCleanup(!CLEAN.on); });
$("cleanDone").addEventListener("click", function () { setCleanup(false); });
/* Switching between Leave out marked and Keep only marked inverts the marks, so the same reports,
   pages and visuals stay left out: what was left out is now what isn't kept, and the other way
   round. Each is marked at the highest level that says it: a whole report, else a whole page,
   else its visuals. With nothing marked there is nothing to invert. Switching straight back, with no
   mark changed in between, gives the marks as they were: when everything was left out, Keep only marked
   has nothing to mark, and the marks must not be lost on the way back. */
function cleanInvertTo(mode) {
  if (mode === CLEAN.mode) return;
  function marksKey(set) { return Array.from(set).sort().join("\n"); }
  var back = CLEAN.flip;
  CLEAN.flip = null;
  if (back && back.mode === mode && back.after === marksKey(CLEAN.marks)) {
    CLEAN.mode = mode;
    CLEAN.marks = new Set(back.marks);
    cleanPaint();
    return;
  }
  if (!CLEAN.marks.size) { CLEAN.mode = mode; cleanPaint(); return; }
  cleanIndex();
  var next = new Set();
  cleanCatalog().forEach(function (r) {
    var rOut = cleanLeftOut("r", r.key);
    var pages = r.pages.map(function (p) {
      return {p: p, out: cleanLeftOut("p", r.key, p.name),
              vis: p.visuals.map(function (v) { return {v: v, out: cleanLeftOut("v", r.key, p.name, v.label)}; })};
    });
    if (mode === "include") {                      // keep what wasn't left out
      if (rOut) return;
      var none = pages.every(function (x) { return !x.out && x.vis.every(function (y) { return !y.out; }); });
      if (none) { next.add(cleanKey("r", r.key)); return; }
      pages.forEach(function (x) {
        if (x.out) return;
        if (x.vis.every(function (y) { return !y.out; })) { next.add(cleanKey("p", r.key, x.p.name)); return; }
        x.vis.forEach(function (y) { if (!y.out) next.add(cleanKey("v", r.key, x.p.name, y.v.label)); });
      });
    } else {                                       // leave out what wasn't kept
      if (rOut) { next.add(cleanKey("r", r.key)); return; }
      pages.forEach(function (x) {
        if (x.out) { next.add(cleanKey("p", r.key, x.p.name)); return; }
        x.vis.forEach(function (y) { if (y.out) next.add(cleanKey("v", r.key, x.p.name, y.v.label)); });
      });
    }
  });
  CLEAN.flip = {mode: CLEAN.mode, marks: Array.from(CLEAN.marks), after: marksKey(next)};
  CLEAN.mode = mode;
  CLEAN.marks = next;
  cleanPaint();
}
$("cleanModeEx").addEventListener("click", function () { cleanInvertTo("exclude"); });
$("cleanModeIn").addEventListener("click", function () { cleanInvertTo("include"); });
$("cleanClear").addEventListener("click", function () { CLEAN.marks.clear(); cleanPaint(); });
$("cleanSave").addEventListener("click", cleanSave);
$("cleanSaved").addEventListener("click", function (e) {
  if (e.target.closest(".cs-copy")) copyCleanCommand();
  else if (e.target.closest(".cs-x")) this.hidden = true;
});
$("cleanList").addEventListener("click", openCleanList);
$("cleanPopClose").addEventListener("click", function () { $("cleanPop").close(); });
$("cleanPop").addEventListener("click", function (e) {
  if (e.target === this) { this.close(); return; }
  if (e.target.closest && e.target.closest("#cleanPopEx")) { cleanInvertTo("exclude"); return; }
  if (e.target.closest && e.target.closest("#cleanPopIn")) { cleanInvertTo("include"); return; }
  var tw = e.target.closest && e.target.closest("[data-open], [data-shut]");
  if (!tw) return;
  var set = tw.hasAttribute("data-shut") ? CLEAN.shut : CLEAN.open, k = tw.getAttribute(tw.hasAttribute("data-shut") ? "data-shut" : "data-open");
  if (set.has(k)) set.delete(k); else set.add(k);
  cleanTree();
  var attr = set === CLEAN.shut ? "data-shut" : "data-open";      // keep the keyboard on the toggle that was pressed
  if (!e.detail) Array.prototype.forEach.call($("cleanTree").querySelectorAll("[" + attr + "]"), function (b) { if (b.getAttribute(attr) === k) b.focus(); });
});
$("cleanPop").addEventListener("change", function (e) {
  var k = e.target.getAttribute && e.target.getAttribute("data-mk");
  if (k) cleanToggle(k);
});
$("cleanFind").addEventListener("input", function (e) { CLEAN.find = e.target.value; cleanTree(); });
/* Marks and, while cleanup is on, the canvas: a click on a visual marks it. This
   runs before the Reports view's own click handling (capture phase). */
$("reportDoc").addEventListener("click", function (e) {
  var b = e.target.closest && e.target.closest(".cmark");
  if (b) { e.preventDefault(); e.stopPropagation(); cleanToggle(b.getAttribute("data-mk")); return; }
  if (!CLEAN.on) return;
  var box = e.target.closest && e.target.closest("g.pv-box[data-cvis]");
  if (!box || (e.target.closest && e.target.closest("[data-go-vid]"))) return;
  var slot = box.closest("[data-cpn]"), sec = box.closest("section.rep");
  if (!slot || !sec) return;
  e.preventDefault(); e.stopPropagation();
  cleanToggle(cleanKey("v", sec.getAttribute("data-rkey"), slot.getAttribute("data-cpn"), box.getAttribute("data-cvis")));
}, true);
