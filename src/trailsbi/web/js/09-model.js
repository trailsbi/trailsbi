/* ---------- Model view: a light, ordered outline of the TMDL ----------
   Every object in the definition, in TMDL order, nested as in the file:
   name, type, key / hidden markers, and buttons for lineage and DAX / M. */
var MKINDS = [
  {k: "table", label: "Tables", icon: "table", c: "var(--table)", of: ["table"]},
  {k: "column", label: "Columns", icon: "column", c: "var(--column)", of: ["column"]},
  {k: "measure", label: "Measures", icon: "measure", c: "var(--measure)", of: ["measure"]},
  {k: "calcgroup", label: "Calculation groups", icon: "calcgroup", c: "var(--calcgroup)", of: ["calculationItem"]},
  {k: "hierarchy", label: "Hierarchies", icon: "v_tree", c: "var(--table)", of: ["hierarchy", "level"]},
  {k: "partition", label: "Partitions", icon: "query", c: "var(--query)", of: ["partition"]},
  {k: "relationship", label: "Relationships", icon: "relationship", c: "var(--model)", of: ["relationship"]},
  {k: "expression", label: "Parameters and expressions", icon: "parameter", c: "var(--query)",
   of: ["expression", "dataSource", "function", "queryGroup"]},
  {k: "role", label: "Roles and permissions", icon: "key", c: "var(--page)",
   of: ["role", "tablePermission", "columnPermission", "roleMembership"]},
  {k: "annotation", label: "Annotations", icon: "o_text", c: "var(--page)",
   of: ["annotation", "extendedProperty", "changedProperty"]},
  {k: "other", label: "Model, cultures and perspectives", icon: "nav_model", c: "var(--page)", of: []}
];
var MKIND_OF = {};
MKINDS.forEach(function (g) { g.of.forEach(function (k) { MKIND_OF[k] = g.k; }); });
function mGroup(k) { return MKIND_OF[k] || "other"; }
/* A row's kind for the filter: like mGroup, but a calculation group's own row counts with its items. */
function mRowGroup(it) { return it.k === "table" && /calculation group/.test(mType(it)) ? "calcgroup" : mGroup(it.k); }
/* Kinds the Model view leaves out: parameters and expressions, annotations,
   and model / culture / perspective entries. */
var MSKIP = {expression: 1, annotation: 1, other: 1};
function mShown(it) { return !MSKIP[mGroup(it.k)] && (state.mdShowAuto || !it.auto); }
function mIcon(it) {
  switch (it.k) {
    case "table": return /field parameter/.test(mType(it)) ? "fieldparam" : /calculation group/.test(mType(it)) ? "calcgroup"
                       : /calculated/.test(mType(it)) ? "calctable" : "table";
    case "column": return /calculated/.test(mType(it)) ? "calccolumn" : "column";
    case "measure": return "measure";
    case "calculationItem": return "calcitem";
    case "hierarchy": return "v_tree";
    case "level": return "column";
    case "partition": return it.l === "DAX" ? "calctable" : "query";
    case "relationship": return "relationship";
    case "expression": return it.t === "parameter" ? "parameter" : "query";
    case "role": return "key";
    case "tablePermission": case "columnPermission": return "filter";
    case "cultureInfo": return "web";
    case "annotation": case "extendedProperty": case "changedProperty": return "o_text";
    case "database": case "dataSource": return "db";
    case "model": return "nav_model";
    default: return /^perspective/.test(it.k) ? "ui_eye" : "v_generic";
  }
}
function mColor(it) {
  if ((it.k === "column" || it.k === "table") && /calculated/.test(mType(it))) return "var(--calc)";
  var g = mRowGroup(it);
  for (var i = 0; i < MKINDS.length; i++) if (MKINDS[i].k === g) return MKINDS[i].c;
  return "var(--page)";
}
state.mdPick = new Set();
state.mdShowAuto = false;                               // Power BI's hidden date tables
state.mdShowRel = false;
state.mdShowRoles = false;
state.mdHoverActions = true;
state.mdSort = "";                                      // the model's own order
state.mdSortDir = "desc";                               // most first; picking the same option again flips it
function mHiddenKind(g) { return (g === "relationship" && !state.mdShowRel) || (g === "role" && !state.mdShowRoles); }

/* Inside a table: partitions, columns, calculated columns, hierarchies, then measures.
   A table with one partition carries its expression itself instead of a partition card. */
function mChildRank(it) {
  if (it.k === "partition") return 0;
  if (it.k === "calculationItem") return 0.5;           // a calculation group's items come first
  if (it.k === "column") return /calculated/.test(mType(it)) ? 2 : 1;
  if (it.k === "hierarchy") return 3;
  if (it.k === "measure") return 4;
  return 6;
}
function mTableLabel(tbl, kids) {
  var parts = kids.filter(function (g) { return g[0].k === "partition"; }).length;
  var cols = kids.filter(function (g) { return g[0].k === "column"; }).length;
  var meas = kids.filter(function (g) { return g[0].k === "measure"; }).length;
  var items = kids.filter(function (g) { return g[0].k === "calculationItem"; }).length;
  if (items || /calculation group/.test(tbl.t))
    return ["calculation group", plural(items, "item", "items"), plural(cols, "column", "columns")].join(" · ");
  var bits = String(tbl.t).split(" · ");                 // e.g. "table", "import"
  var type = bits[0], mode = bits[1] ? bits[1].charAt(0).toUpperCase() + bits[1].slice(1) : "";
  return [type, mode, parts > 1 ? plural(parts, "partition", "partitions") : "",
          plural(cols, "column", "columns"), plural(meas, "measure", "measures")].filter(Boolean).join(" · ");
}
function mArrange(list) {
  var out = [], i = 0;
  while (i < list.length) {
    var it = list[i];
    if (it.k !== "table") { out.push(it); i++; continue; }
    var j = i + 1, kids = [];
    while (j < list.length && list[j].d > it.d) {
      var start = j, head = list[j];
      j++;
      while (j < list.length && list[j].d > head.d) j++;
      kids.push(list.slice(start, j));
    }
    var tbl = Object.assign({}, it), parts = kids.filter(function (g) { return g[0].k === "partition"; });
    tbl.t = mTableLabel(it, kids);
    tbl.table = true;
    tbl.size = mTableSize(it, kids);
    if (parts.length === 1) {                             // one partition: its expression lives on the table card
      if (parts[0][0].x) { tbl.x = parts[0][0].x; tbl.l = parts[0][0].l; }
      kids = kids.filter(function (g) { return g[0].k !== "partition"; });
    }
    out.push(tbl);
    kids.map(function (g, idx) { return {g: g, idx: idx, r: mChildRank(g[0])}; })
        .sort(function (a, b) { return a.r - b.r || a.idx - b.idx; })
        .forEach(function (x) { Array.prototype.push.apply(out, x.g); });
    i = j;
  }
  return out;
}

/* A row's kind is the first part of its line ("calculated table · Import · ..."), never the counts after it: Sort
   by adds "· 1 calculated column" to a table's line. */
function mType(it) { return String(it.t || "").split(" · ")[0]; }
/* A card header's summary, with the design system's phone form (tb-summary): the words, and under 600px the
   counts with muted icons instead. parts: [count, one, many, icon]. */
function summaryCounts(parts) {
  return h("span", {"class": "muted tb-summary"}, [
    h("span", {"class": "tb-summary__text"}, parts.map(function (p) { return plural(p[0], p[1], p[2]); }).join(" · ")),
    h("span", {"class": "tb-summary__icons", "aria-hidden": "true"}, parts.map(function (p) {
      return h("span", {"class": "tb-count", title: plural(p[0], p[1], p[2])}, [icon(p[3], 14), String(p[0])]);
    }))
  ]);
}
/* What Sort by goes by. The label is for the counts a table's row doesn't have already. */
var MSORTS = {steps: ["Power Query step", "Power Query steps"], columns: null,
              calculated: ["calculated column", "calculated columns"], measures: null};
function mTableSize(tbl, kids) {
  var node = tbl.id ? byId.get(tbl.id) : null, heads = kids.map(function (g) { return g[0]; });
  var cols = heads.filter(function (x) { return x.k === "column"; });
  return {steps: ((node && node.detail && node.detail.steps) || []).length, columns: cols.length,
          calculated: cols.filter(function (x) { return /calculated/.test(mType(x)); }).length,
          measures: heads.filter(function (x) { return x.k === "measure"; }).length};
}
/* The rows with the biggest tables first, each with what is in it. Tables of the same size, and
   everything that isn't a table, stay in the model's order. */
function mSortTables(list, by, dir) {
  var up = dir === "asc";
  if (!by && !up) return list;
  var blocks = [];
  list.forEach(function (it) {
    if (it.d === 0 || !blocks.length) blocks.push([it]); else blocks[blocks.length - 1].push(it);
  });
  var tables = blocks.filter(function (b) { return b[0].table; });
  var sorted = tables.map(function (b, i) { return {b: b, i: i}; })
    .sort(function (x, y) {                               // most first, or fewest first; Model order, or its reverse
      var d = by ? y.b[0].size[by] - x.b[0].size[by] : 0;
      return (up ? -d : d) || (up && !by ? y.i - x.i : x.i - y.i);
    });
  var words = MSORTS[by], at = 0, out = [];
  if (words) tables.forEach(function (b) { b[0].t += " · " + plural(b[0].size[by], words[0], words[1]); });
  blocks.forEach(function (b) { Array.prototype.push.apply(out, b[0].table ? sorted[at++].b : b); });
  return out;
}

/* A live-connected semantic model: the folder holds a connection, not a model.
   Shown with the same cards as the outline so the page reads consistently. */
function liveBlock(m) {
  var L = m.live;
  var out = [
    h("p", {"class": "note"}, "This semantic model is a live connection. Its tables, columns and " +
      "measures are defined in the model it points at, so the project has nothing to list " +
      "here beyond the connection itself."),
    h("div", {"class": "mrow card", "data-info": 1, "data-p": -1, style: "--c:var(--source)"}, [
      h("span", {"class": "bar"}), h("span", {"class": "mtw-sp"}), icon(L.icon || "db", 16),
      h("span", {"class": "mn"}, L.database || L.server), h("span", {"class": "mt"}, L.connector),
      h("span", {"class": "macts"}, m.liveId ? h("button", {"class": "mlin", "data-go-id": m.liveId, title: "Show in lineage",
        "aria-label": "Show this connection in the lineage map"}, icon("nav_lineage", 14)) : null)
    ])
  ];
  [[L.server.indexOf("://") > 0 ? "cloud" : "db", L.server, "Server"],
   ["db", L.database, "Database"], ["table", L.cube, "Perspective"],
   ["relationship", L.typeLabel, "Connection type"]]
    .forEach(function (r) {
      if (!r[1]) return;
      out.push(h("div", {"class": "mrow card", "data-info": 1, "data-p": -1, style: "--c:var(--rule);margin-left:24px"}, [
        h("span", {"class": "bar"}), h("span", {"class": "mtw-sp"}), icon(r[0], 16),
        h("span", {"class": "mn"}, r[1]), h("span", {"class": "mt"}, r[2])
      ]));
    });
  return out;
}

/* A row's health and AI readiness buttons, when it has findings. */
function issueButtons(it) {
  var e = it.id ? issuesFor(it.id) : null;
  if (!e) return null;
  var meta = function (kind, count, label, ic) {
    return h("button", {"class": "mhealth", "data-issue": kind, "data-id": it.id, "data-label": it.n, "data-kind": it.k,
                        "data-table": it.tb || "", title: label}, [String(count), icon(ic, 14)]);
  };
  return [e.h ? meta("health", e.h, plural(e.h, "health finding", "health findings"), "nav_health") : null,
          e.a ? meta("ai", e.a, plural(e.a, "AI readiness finding", "AI readiness findings"), "nav_ai") : null];
}
function modelBlock(m) {
  var out = mSortTables(mArrange((m.outline || []).filter(mShown)), state.mdSort, state.mdSortDir), cnt = {table: 0, column: 0, measure: 0};
  out.forEach(function (it) { if (cnt[it.k] !== undefined) cnt[it.k]++; });
  var body = h("div", {"class": "mbody"});
  var sec = h("section", {"class": "rep mdl", id: "mod-" + m.key, "data-mkey": m.key}, [
    h("button", {"class": "rep-h", "aria-expanded": "true", title: "Click to collapse this semantic model"}, [
      icon("ws_model", 20, "k-model"), m.name,
      m.live ? h("span", {"class": "muted"}, m.live.typeLabel)
        : summaryCounts([[cnt.table, "table", "tables", "table"], [cnt.column, "column", "columns", "column"],
                         [cnt.measure, "measure", "measures", "measure"]]),
      h("span", {"class": "rep-chev"})
    ]),
    body
  ]);
  if (!out.length && m.live) { addKids(body, liveBlock(m)); return sec; }
  if (!out.length) { addKids(body, h("p", {"class": "muted"}, "No objects could be read from this semantic model.")); return sec; }
  var stack = [];
  out.forEach(function (it, i) {
    while (stack.length && out[stack[stack.length - 1]].d >= it.d) stack.pop();
    it._p = stack.length ? stack[stack.length - 1] : -1;
    it._kids = 0;
    if (it._p >= 0) out[it._p]._kids++;
    stack.push(i);
  });
  var rows = [];
  out.forEach(function (it, i) {
    var node = it.id ? byId.get(it.id) : null;
    var isKey = it.key || (node && node.relkey);
    var hidden = it.h || (node && node.hidden);
    var open = !(it._kids && it.d === 0 && it.k !== "model");      // top-level objects start closed
    rows.push(h("div", {"class": "mrow card", "data-i": i, "data-p": it._p, "data-g": mRowGroup(it), "data-id": it.id || null,
                        "data-open": it._kids ? (open ? 1 : 0) : null,
                        style: "--c:" + mColor(it) + ";margin-left:" + (it.d * 24) + "px"}, [
      h("span", {"class": "bar"}),
      it._kids ? h("button", {"class": "mtw", "aria-label": "Show or hide contents"}) : h("span", {"class": "mtw-sp"}),
      icon(mIcon(it), 16),
      h("span", {"class": "mn" + (hidden ? " hid" : "")}, it.n),
      h("span", {"class": "mt"}, it.t),
      isKey ? h("span", {"class": "mk", title: "Key"}, icon("key", 14)) : null,
      hidden ? h("span", {"class": "mk", title: "Hidden"}, icon("hidden", 14)) : null,
      it._kids && !it.table ? h("span", {"class": "mcount"}, it._kids) : null,
      h("span", {"class": "macts"}, [
        issueButtons(it),
        it.x ? h("button", {"class": "mcodebtn", title: "Show the " + it.l + " expression"}, it.l) : null,
        it.id ? h("button", {"class": "mlin", "data-go-id": it.id, title: "Show in lineage",
                             "aria-label": "Show " + it.n + " in the lineage map"}, icon("nav_lineage", 14)) : null
      ])
    ]));
    if (it.x) rows.push(codeBlock(it.x, it.l === "DAX" ? "dax" : "m",
                                  {"class": "mcode", "data-i": i, hidden: true, style: "margin-left:" + (it.d * 24 + 24) + "px"}));
  });
  addKids(body, rows);
  return sec;
}
function buildModel() {
  var out = [];
  if (!MODELS.length) {
    var ext = REPORTS.length && REPORTS[0].external;
    out.push(h("p", {"class": "muted"}, ext
      ? ["The report connects live to the published semantic model ", h("b", null, ext),
         ", so its tables are not in this project. The lineage shows the fields the report uses."]
      : "No semantic model was found in this project."));
  }
  (D.meta.models || []).forEach(function (m) { out.push(modelBlock(m)); });
  fill($("modelDoc"), out);
  applyModelView();
}
/* Which rows show: kind filter and search show matches with their parents;
   otherwise the tree's open / closed state decides. */
var MHITS = [];
/* Index of a row's parent, or -1 at the top. Parsed strictly: a missing
   data-p must not read as row 0, which would loop for ever. */
function mParent(r) {
  var v = r && r.getAttribute("data-p");
  var n = v === null || v === "" ? NaN : parseInt(v, 10);
  return n >= 0 ? n : -1;
}
/* One model's rows, measured once and kept on the section. A large model holds
   thousands of rows, so re-reading each row's name and hunting for its DAX
   block on every keystroke would make searching feel like a hang. */
function mdRows(sec) {
  var c = sec.__mrows;
  if (c) return c;
  var rows = Array.prototype.slice.call(sec.querySelectorAll(".mrow:not([data-info])"));
  var codes = {};
  sec.querySelectorAll("pre.mcode[data-i]").forEach(function (e) { codes[e.getAttribute("data-i")] = e; });
  c = sec.__mrows = {
    rows: rows,
    name: rows.map(function (r) { return r.querySelector(".mn"); }),
    kind: rows.map(function (r) { return r.getAttribute("data-g"); }),
    parent: rows.map(mParent),
    code: rows.map(function (_, i) { return codes[i] || null; }),
    text: rows.map(function (r) {
      var n = r.querySelector(".mn"), t = r.querySelector(".mt");
      return ((n ? n.textContent : "") + " " + (t ? t.textContent : "")).toLowerCase();
    })
  };
  return c;
}
function applyModelView() {
  var q = (state.query || "").toLowerCase(), picks = state.mdPick, filtering = !!q || picks.size > 0;
  MHITS = [];
  $("modelDoc").querySelectorAll("section.mdl").forEach(function (sec) {
    if (sec.classList.contains("out-scope")) return;      // a workspace model left out of scope
    var c = mdRows(sec), rows = c.rows;
    var show = new Array(rows.length).fill(false), ctx = new Array(rows.length).fill(false), any = false;
    var blocked = c.kind.map(mHiddenKind);
    rows.forEach(function (r, i) {
      clearMarks(r);
      if (!filtering || blocked[i]) return;
      var okKind = !picks.size || picks.has(c.kind[i]);
      var okText = !q || c.text[i].indexOf(q) >= 0;
      if (okKind && okText) {
        show[i] = true; any = true; MHITS.push(r);
        for (var p = c.parent[i]; p >= 0; p = c.parent[p]) { if (!show[p]) ctx[p] = true; }
      }
    });
    rows.forEach(function (r, i) {
      var vis;
      if (blocked[i]) vis = false;
      else if (filtering) vis = show[i] || ctx[i];
      else {
        vis = true;
        for (var p = c.parent[i]; p >= 0; p = c.parent[p])
          if (rows[p].getAttribute("data-open") === "0") { vis = false; break; }
      }
      r.hidden = !vis;
      r.classList.toggle("ctx", filtering && ctx[i] && !show[i]);
      if (q && show[i]) markText(c.name[i], q);
      if (c.code[i] && !vis) c.code[i].hidden = true;
    });
    sec.hidden = filtering && !any;
    if (filtering && any) sec.classList.remove("collapsed");
  });
  if (typeof updateSearchUi === "function") updateSearchUi();
}
/* Kind filter in the toolbar, working like the one on the lineage map. */
var mdBox = $("mdTypes");
var mdAll = document.createElement("button");
mdAll.className = "t-all"; mdAll.textContent = "All"; mdAll.title = "All object kinds";
mdAll.addEventListener("click", function () { if (!state.mdPick.size) return; state.mdPick.clear(); syncMdTypes(); applyModelView(); });
mdBox.appendChild(mdAll);
var PRESENT = new Set();
(D.meta.models || []).forEach(function (m) {
  (m.outline || []).forEach(function (it) { if (!MSKIP[mGroup(it.k)]) PRESENT.add(mRowGroup(it)); });
});
MKINDS.forEach(function (g) {
  if (!PRESENT.has(g.k)) return;
  var b = document.createElement("button");
  b.dataset.k = g.k; b.title = g.label; b.setAttribute("aria-label", g.label);
  b.style.setProperty("--c", g.c);
  b.appendChild(h("span", {style: "display:flex;color:" + g.c}, icon(g.icon, 16)));
  b.addEventListener("click", function () {
    if (state.mdPick.has(g.k)) state.mdPick.delete(g.k); else state.mdPick.add(g.k);
    syncMdTypes(); applyModelView();
  });
  mdBox.appendChild(b);
});
function syncMdTypes() {
  mdBox.querySelectorAll("button[data-k]").forEach(function (b) {
    b.hidden = mHiddenKind(b.dataset.k);
    if (b.hidden) state.mdPick.delete(b.dataset.k);
  });
  var picking = state.mdPick.size > 0;
  mdAll.classList.toggle("picked", !picking);
  mdBox.querySelectorAll("button[data-k]").forEach(function (b) {
    var on = state.mdPick.has(b.dataset.k);
    b.classList.toggle("picked", on);
    b.classList.toggle("dim", picking && !on);
    b.setAttribute("aria-pressed", String(on));
  });
}
function syncMdView() {
  $("mdShowAuto").checked = state.mdShowAuto;
  var listOnly = state.mdMode !== "diagram";
  $("mdSortBox").hidden = !listOnly || openTab() !== "model";
  syncSortMenu();
  $("mdViewPop").querySelectorAll("label.mdlist").forEach(function (l) { l.hidden = !listOnly; });
  $("mdShowRel").checked = state.mdShowRel;
  $("mdShowRoles").checked = state.mdShowRoles;
  $("mdHoverActions").checked = $("hvHoverActions").checked = state.mdHoverActions;   // one setting, on both views
  fill($("hvViewBtn"), viewButtonKids(state.mdHoverActions ? 0 : 1));
  document.body.classList.toggle("show-actions", !state.mdHoverActions);
  var changed = (state.mdShowAuto ? 1 : 0) + (listOnly ? (state.mdShowRel ? 1 : 0) +
                (state.mdShowRoles ? 1 : 0) + (state.mdHoverActions ? 0 : 1) : 0);
  fill($("mdViewBtn"), viewButtonKids(changed));
}
$("mdViewBtn").addEventListener("click", function (e) {
  e.stopPropagation();
  var open = $("mdViewPop").hidden;
  closeMenus("mdViewPop");
  $("mdViewPop").hidden = !open;
  $("mdViewBtn").setAttribute("aria-expanded", String(open));
});
$("mdViewPop").addEventListener("click", function (e) { e.stopPropagation(); });
/* Auto date tables change the outline itself, so the page is rebuilt rather
   than just re-filtered: the header counts and the tree have to follow. */
$("mdShowAuto").addEventListener("change", function (e) {
  state.mdShowAuto = e.target.checked; syncMdView(); buildModel(); buildDiagram();
});
/* Sorting rebuilds the list; what was open or collapsed stays so. */
/* Sort by: a menu like View options. The picked option shows its direction where a tick would be: most first
   when picked, and picking it again flips it to fewest first, and back. */
var MSORT_OPTS = [["", "Model order"], ["steps", "Applied M steps"], ["columns", "Columns"],
                  ["calculated", "Calculated columns"], ["measures", "Measures"]];
function syncSortMenu() {
  var dir = state.mdSortDir, cur = MSORT_OPTS.filter(function (o) { return o[0] === state.mdSort; })[0] || MSORT_OPTS[0];
  fill($("mdSortBtn"), [icon("sort_" + dir, 16), h("span", {"class": "tb-sort__value"}, cur[1]), icon("ui_chev", 14, "tb-chev")]);
  $("mdSortBtn").classList.toggle("tb-sort__btn--active", !!state.mdSort || dir === "asc");   // a dot on phones: not Model order
  $("mdSortBtn").setAttribute("aria-label", "Sort by " + cur[1] + ", " + (dir === "asc" ? "fewest first" : "most first"));
  fill($("mdSortPop"), [h("h5", null, "Sort by")].concat(MSORT_OPTS.map(function (o) {
    var on = o[0] === state.mdSort, d = on ? dir : "desc";
    return h("button", {"class": "tb-menu__item", role: "menuitemradio", type: "button", "data-sort": o[0],
                        "aria-checked": String(on), "data-dir": on ? dir : null,
                        "aria-label": o[1] + (on ? ", " + (dir === "asc" ? "fewest first" : "most first") : "")},
             [icon("sort_" + d, 16, "tb-menu__dir"), o[1]]);
  })));
}
$("mdSortBtn").addEventListener("click", function (e) {
  e.stopPropagation();
  var open = $("mdSortPop").hidden;
  closeMenus("mdSortPop");
  $("mdSortPop").hidden = !open;
  $("mdSortBtn").setAttribute("aria-expanded", String(open));
});
$("mdSortPop").addEventListener("click", function (e) {
  e.stopPropagation();
  var b = e.target.closest && e.target.closest("[data-sort]");
  if (b) setModelSort(b.getAttribute("data-sort"));
});
/* Sorting rebuilds the list; what was open or collapsed stays so. */
function setModelSort(by) {
  var doc = $("modelDoc"), key = function (r) { return r.closest("section.mdl").getAttribute("data-mkey") + "\u241f" + r.getAttribute("data-id"); };
  var open = new Set(Array.from(doc.querySelectorAll('.mrow[data-id][data-open="1"]')).map(key));
  var shut = new Set(Array.from(doc.querySelectorAll("section.mdl.collapsed")).map(function (s) { return s.getAttribute("data-mkey"); }));
  if (by === state.mdSort) state.mdSortDir = state.mdSortDir === "desc" ? "asc" : "desc";
  else { state.mdSort = by; state.mdSortDir = "desc"; }
  syncSortMenu();
  buildModel();
  doc.querySelectorAll(".mrow[data-id][data-open]").forEach(function (r) { r.setAttribute("data-open", open.has(key(r)) ? "1" : "0"); });
  doc.querySelectorAll("section.mdl").forEach(function (s) {
    if (!shut.has(s.getAttribute("data-mkey"))) return;
    s.classList.add("collapsed");
    s.querySelector(".rep-h").setAttribute("aria-expanded", "false");
  });
  if (WORKSPACE) applyScopeToDocs();
  applyModelView();
}
$("mdShowRel").addEventListener("change", function (e) { state.mdShowRel = e.target.checked; syncMdView(); syncMdTypes(); applyModelView(); });
$("mdShowRoles").addEventListener("change", function (e) { state.mdShowRoles = e.target.checked; syncMdView(); syncMdTypes(); applyModelView(); });
["mdHoverActions", "hvHoverActions"].forEach(function (id) {
  $(id).addEventListener("change", function (e) { state.mdHoverActions = e.target.checked; syncMdView(); });
});
$("hvViewBtn").addEventListener("click", function (e) {
  e.stopPropagation();
  var open = $("hvViewPop").hidden;
  closeMenus("hvViewPop");
  $("hvViewPop").hidden = !open;
  $("hvViewBtn").setAttribute("aria-expanded", String(open));
});
$("hvViewPop").addEventListener("click", function (e) { e.stopPropagation(); });
syncMdView();
syncMdTypes();
$("modelDoc").addEventListener("click", function (e) {
  var t = e.target;
  var iss = t.closest && t.closest("[data-issue]");
  if (iss) {
    e.stopPropagation();
    state.issueEntity = {id: iss.getAttribute("data-id"), label: iss.getAttribute("data-label"),
                         kind: iss.getAttribute("data-kind"), table: iss.getAttribute("data-table")};
    if (!issueMatches(state.query, state.issueEntity)) clearSearch();   // a search here may match what Health doesn't look at
    switchTab(iss.getAttribute("data-issue") === "ai" ? "ai" : "health");
    buildHealth();
    buildAI();
    return;
  }
  var lin = t.closest && t.closest(".mlin");
  if (lin) { e.stopPropagation(); go(lin.getAttribute("data-go-id")); return; }
  var cb = t.closest && t.closest(".mcodebtn");
  if (cb) {
    var row = cb.closest(".mrow"), pre = row.nextElementSibling;
    if (pre && pre.classList.contains("mcode")) { pre.hidden = !pre.hidden; cb.classList.toggle("on", !pre.hidden); }
    return;
  }
  var head = t.closest && t.closest(".rep-h");
  if (head) {
    var sec = head.closest("section.mdl"), closed = sec.classList.toggle("collapsed");
    head.setAttribute("aria-expanded", String(!closed));
    return;
  }
  var r = t.closest && t.closest(".mrow[data-open]");
  if (r) {
    r.setAttribute("data-open", r.getAttribute("data-open") === "1" ? "0" : "1");
    applyModelView();
  }
});
