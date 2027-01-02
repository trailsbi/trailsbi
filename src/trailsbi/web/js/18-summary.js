/* ---------- Summary: how big the analysis is, enough to make a sample of the same size ---------- */
/* What the Summary counts. d: {nodes, edges, pages, models, reports, workspaces}. Tables that
   Power BI makes for automatic date/time are only counted as such: turning the setting on makes them again. */
function summaryOf(d) {
  var node = new Map(d.nodes.map(function (n) { return [n.id, n]; })), from = new Map(), fields = new Map(), depths = new Map();
  var calculated = function (n) { return n.type === "measure" || (n.type === "column" && n.sub === "calculated"); };
  d.edges.forEach(function (e) {
    var a = node.get(e[0]), b = node.get(e[1]);
    if (!a || !b || (a.type !== "column" && a.type !== "measure")) return;
    var into = calculated(b) ? from : b.type === "visual" ? fields : null;
    if (!into) return;
    if (!into.has(e[1])) into.set(e[1], new Set());
    into.get(e[1]).add(e[0]);
  });
  // The longest way down to a column of data. `open` stops a circular reference.
  var depth = function (id, open) {
    if (depths.has(id)) return depths.get(id);
    if (open.has(id)) return 0;
    open.add(id);
    var most = 0;
    (from.get(id) || []).forEach(function (u) { most = Math.max(most, depth(u, open) + 1); });
    open.delete(id);
    depths.set(id, most);
    return most;
  };
  var stepsOf = function (id) { var n = node.get(id); return ((n && n.detail && n.detail.steps) || []).length; };
  var models = d.models.map(function (m) {
    var o = {name: m.name, live: !!m.live, tables: [], relationships: 0, queries: 0, steps: 0, autoDate: 0, depth: {}}, t = null;
    (m.outline || []).forEach(function (it) {
      if (it.d === 0) t = null;
      if (it.k === "table") {
        if (it.auto) { o.autoDate++; return; }
        t = {columns: 0, calculated: 0, measures: 0, steps: stepsOf(it.id)};
        o.tables.push(t); o.steps += t.steps;
      } else if (it.auto) return;
      else if (it.k === "relationship") o.relationships++;
      else if (it.k === "expression" && it.t !== "parameter") { o.queries++; o.steps += stepsOf(it.id); }
      else if (!t) return;
      else if (it.k === "column") t[/^calculated column/.test(it.t) ? "calculated" : "columns"]++;
      else if (it.k === "measure") t.measures++;
      else if (it.k === "partition" && it.l === "M") o.queries++;
    });
    d.nodes.forEach(function (n) {
      if (n.type !== "measure" || n.sub === "missing" || n.mkey !== m.key) return;
      var k = depth(n.id, new Set());
      o.depth[k] = (o.depth[k] || 0) + 1;
    });
    return o;
  });
  var at = new Map(d.models.map(function (m, i) { return [m.key, i + 1]; }));
  var reports = d.reports.map(function (r) {
    return {name: r.name, model: at.get(r.model) || null, pages: d.pages.filter(function (p) { return p.rkey === r.key; }).map(function (p) {
      return {visuals: p.visuals.length, other: p.other || 0,
              fields: p.visuals.map(function (v) { return (fields.get(v) || new Set()).size; })};
    })};
  });
  var add = function (list, f) { return list.reduce(function (n, x) { return n + f(x); }, 0); };
  var inTables = function (k) { return add(models, function (m) { return add(m.tables, function (t) { return t[k]; }); }); };
  var inModels = function (k) { return add(models, function (m) { return m[k]; }); };
  var onPages = function (f) { return add(reports, function (r) { return add(r.pages, f); }); };
  return {models: models, reports: reports, total: {
    workspaces: d.workspaces, models: models.length, tables: add(models, function (m) { return m.tables.length; }),
    columns: inTables("columns"), calculated: inTables("calculated"), measures: inTables("measures"),
    relationships: inModels("relationships"), sources: d.nodes.filter(function (n) { return n.type === "source"; }).length,
    queries: inModels("queries"), steps: inModels("steps"), reports: reports.length, pages: onPages(function () { return 1; }),
    visuals: onPages(function (p) { return p.visuals; }), other: onPages(function (p) { return p.other; }), autoDate: inModels("autoDate")
  }};
}
// [what it counts, one, more, colour, icon]. Calculated columns amber and relationships gray, as board S01 (2 Jan 2027).
var SUM_TILES = [
  ["workspaces", "workspace", "workspaces", "page", "nav_workspace"], ["models", "semantic model", "semantic models", "table", "ws_model"],
  ["tables", "table", "tables", "table", "table"], ["columns", "data column", "data columns", "column", "column"],
  ["calculated", "calculated column", "calculated columns", "calc", "calccolumn"], ["measures", "measure", "measures", "measure", "measure"],
  ["relationships", "relationship", "relationships", "muted", "relationship"], ["sources", "data source", "data sources", "source", "db"],
  ["queries", "Power Query query", "Power Query queries", "query", "query"], ["reports", "report", "reports", "page", "nav_report"],
  ["pages", "page", "pages", "page", "page"], ["visuals", "data visual", "data visuals", "visual", "v_column"]
];
var SUM_HEAD = ["Tables", "Data columns", "Calculated columns", "Measures", "Relationships", "Queries", "Steps"];
function sumModelRows(S, hide) {
  var add = function (m, k) { return m.tables.reduce(function (n, t) { return n + t[k]; }, 0); };
  return S.models.map(function (m, i) {
    var name = (hide ? "Model " + (i + 1) : m.name) + (m.live ? " (live connection)" : "");
    return [name].concat(m.live ? SUM_HEAD.map(function () { return "–"; }) :
      [m.tables.length, add(m, "columns"), add(m, "calculated"), add(m, "measures"), m.relationships, m.queries, m.steps]);
  });
}
/* [what, smallest, typical (the median), largest] */
function sumSpread(S) {
  var tables = [], pages = [], fields = [];
  S.models.forEach(function (m) { tables = tables.concat(m.tables); });
  S.reports.forEach(function (r) { pages = pages.concat(r.pages); });
  pages.forEach(function (p) { fields = fields.concat(p.fields); });
  var row = function (what, list) {
    list = list.slice().sort(function (a, b) { return a - b; });
    return list.length ? [what, list[0], list[Math.ceil(list.length / 2) - 1], list[list.length - 1]] : null;
  };
  var of = function (list, k) { return list.map(function (x) { return x[k]; }); };
  return [
    row("Data columns per table", of(tables, "columns")), row("Calculated columns per table", of(tables, "calculated")),
    row("Measures per table", of(tables, "measures")), row("Power Query steps per table", of(tables, "steps")),
    row("Pages per report", S.reports.map(function (r) { return r.pages.length; })),
    row("Data visuals per page", of(pages, "visuals")), row("Fields per data visual", fields)
  ].filter(Boolean);
}
/* How far the measures are from the data, as a sentence. Those that use no column don't count. */
function sumDepth(S) {
  var all = [];
  S.models.forEach(function (m) {
    Object.keys(m.depth).forEach(function (k) { for (var i = 0; +k && i < m.depth[k]; i++) all.push(+k); });
  });
  if (!all.length) return "";
  all.sort(function (a, b) { return a - b; });
  var typical = all[Math.ceil(all.length / 2) - 1], most = all[all.length - 1];
  return "Measures are " + (typical === most ? "at most " + plural(most, "step", "steps") + " from the data columns."
    : "typically " + plural(typical, "step", "steps") + " from the data columns, and at most " + most + ".");
}
var SPREAD_HEAD = ["Smallest", "Typical", "Largest"];
function summaryText(S, hide) {
  var line = function (cells) { return "| " + cells.map(function (c) { return String(c).replace(/\|/g, "\\|"); }).join(" | ") + " |"; };
  var table = function (head, rows) { return [line(head), line(head.map(function (_, i) { return i ? "---:" : "---"; }))].concat(rows.map(line)).join("\n"); };
  var parts = ["# Size of the analysis", SUM_TILES.filter(function (t) { return S.total[t[0]] !== null; }).map(function (t) {
    return "- " + plural(S.total[t[0]], t[1], t[2]);
  }).concat(S.total.autoDate ? ["- " + plural(S.total.autoDate, "automatic date table", "automatic date tables") + ", not counted above"] : []).join("\n")];
  if (S.models.length) parts.push("## Semantic models", table(["Model"].concat(SUM_HEAD), sumModelRows(S, hide)));
  if (S.reports.length) parts.push("## Reports", table(["Report", "Semantic model", "Pages", "Data visuals", "Non-data visuals"], S.reports.map(function (r, i) {
    var add = function (k) { return r.pages.reduce(function (n, p) { return n + p[k]; }, 0); };
    return [hide ? "Report " + (i + 1) : r.name, !r.model ? "–" : hide ? "Model " + r.model : S.models[r.model - 1].name, r.pages.length, add("visuals"), add("other")];
  })));
  parts.push("## Spread", table([""].concat(SPREAD_HEAD), sumSpread(S)));
  if (sumDepth(S)) parts.push(sumDepth(S));
  return parts.join("\n\n") + "\n";
}
/* The Summary page: everything the analysis ran on, whatever the scope of the other views. */
function summaryNow() {
  var spaces = new Set(MODELS.concat(REPORTS).map(function (x) { return x.space || ""; }));
  return summaryOf({nodes: D.nodes, edges: D.edges, pages: D.pages, models: MODELS, reports: REPORTS,
                    workspaces: WORKSPACE ? spaces.size : null});
}
function buildSummary() {
  var S = summaryNow(), depth = sumDepth(S);
  var table = function (title, head, rows) {               // the title is the first heading
    // tb-table--stack: on phones each row becomes label and value lines (the design system's stacked table).
    return h("table", {"class": "sum-tbl tb-table--stack"}, [
      h("thead", null, h("tr", null, [title].concat(head).map(function (x) { return h("th", {scope: "col"}, x); }))),
      h("tbody", null, rows.map(function (r) { return h("tr", null, r.map(function (x, i) {
        return h("td", i ? {"data-label": head[i - 1]} : null, typeof x === "number" ? x.toLocaleString("en-US") : x); })); }))]);
  };
  var section = function (body) { return h("section", {"class": "rep sum-body"}, body); };
  // View headers (approved 1 Jan 2027): one Copy summary split button at the right of the title row; its arrow
  // opens one item, Anonymized summary, with a copy icon.
  var main = h("button", {"class": "tb-btn tb-btn--primary sum-copy", type: "button",
                          title: "Copies the figures as text, with the names of the semantic models and reports"},
               [icon("ui_copy", 14), h("span", null, "Copy summary")]);
  main.addEventListener("click", function () { copySummary(main, "Copy summary", summaryText(S, false)); });
  var arrow = h("button", {"class": "tb-btn tb-btn--primary sum-more", type: "button", "aria-haspopup": "menu", "aria-expanded": "false",
                           "aria-controls": "sumMenu", "aria-label": "More ways to copy", title: "More ways to copy"}, icon("ui_chev", 14));
  var anon = h("button", {"class": "tb-menu__item", role: "menuitem", type: "button",
                          title: "The same figures, with Model 1 and Report 1 instead of names"}, [icon("ui_copy", 14), h("span", null, "Anonymized summary")]);
  var menu = h("div", {"class": "pop tb-menu sum-menu", id: "sumMenu", role: "menu", "aria-label": "Copy", hidden: true}, anon);
  function openMenu(yes) { menu.hidden = !yes; arrow.setAttribute("aria-expanded", String(yes)); if (yes) anon.focus(); }
  arrow.addEventListener("click", function (e) { e.stopPropagation(); openMenu(menu.hidden); });
  anon.addEventListener("click", function (e) { e.stopPropagation(); openMenu(false); copySummary(main, "Copy summary", summaryText(S, true)); });
  menu.addEventListener("keydown", function (e) { if (e.key === "Escape") { e.stopPropagation(); openMenu(false); arrow.focus(); } });
  sumMenuClose = function () { openMenu(false); };
  fill($("sumActs"), h("div", {"class": "tb-split sum-split"}, [main, h("span", {"class": "tb-split__div", "aria-hidden": "true"}), arrow, menu]));
  fill($("sumDoc"), [
    h("div", {"class": "sum-top"}, [
      // The view header says what Summary is for; only the automatic date tables' note stays here.
      S.total.autoDate ? h("p", {"class": "muted"}, plural(S.total.autoDate, "automatic date table is", "automatic date tables are") + " left out.") : null,
    ]),
    h("div", {"class": "hstats"}, SUM_TILES.filter(function (t) { return S.total[t[0]] !== null; }).map(function (t) {
      var n = S.total[t[0]];
      return h("div", {"class": "hstat card plain", style: "--c:var(--" + t[3] + ")"}, [h("span", {"class": "bar"}), icon(t[4], 18), h("b", null, n.toLocaleString("en-US")), h("small", null, n === 1 ? t[1] : t[2])]);
    })),
    S.models.length ? section(table("Semantic models", SUM_HEAD, sumModelRows(S, false))) : null,
    section([table("How it is spread", SPREAD_HEAD, sumSpread(S)), depth ? h("p", {"class": "muted"}, depth) : null])
  ]);
}
/* A click anywhere else closes Summary's copy menu (one listener, whichever summary was built last). */
var sumMenuClose = null;
document.addEventListener("click", function () { if (sumMenuClose) sumMenuClose(); });
function copySummary(b, label, text) {
  var done = function () {
    fill(b, [icon("ui_check", 14), h("span", null, "Copied")]);
    setTimeout(function () { fill(b, [icon("ui_copy", 14), h("span", null, label)]); }, 1600);
  };
  var fallback = function () { if (copyWithTextarea(text)) done(); else toast("Copying is blocked here."); };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback);
  else fallback();
}
