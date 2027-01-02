/* ---------- Health: Best Practice Analyzer rules plus lineage checks ---------- */
var HCATS = ["Error Prevention", "Performance", "DAX Expressions", "Maintenance", "Naming Conventions", "Formatting"];
var ISSUES = {};                                        // node id -> {h: n, a: n}
(function () {
  var add = function (list, key) {
    (list || []).forEach(function (r) {
      r.items.forEach(function (it) {
        if (!it.id) return;
        var e = ISSUES[it.id] || (ISSUES[it.id] = {h: 0, a: 0});
        e[key]++;
      });
    });
  };
  add(D.health, "h");
  add(D.ai, "a");
})();
function issuesFor(id) { return ISSUES[id] || null; }
var KIND_WORD = {table: "table", column: "column", measure: "measure", partition: "partition", hierarchy: "hierarchy",
                 level: "level", calculationItem: "calculation item", relationship: "relationship", role: "role",
                 expression: "query", tablePermission: "table permission", model: "semantic model"};
function entityWhere(e) {
  var word = KIND_WORD[e.kind] || e.kind || "";
  var n = e.id ? byId.get(e.id) : null;
  if (e.kind === "column" && n && n.sub === "calculated") word = "calculated column";
  return word + (e.table ? " in table " + e.table : "");
}
state.issueEntity = null;                               // {id, label} when filtered from the Model view
// One severity palette on every screen, from the design system: error red, warning orange, info blue.
var HSEV = {3: {k: "error", label: "Error", c: "var(--tb-danger)", ic: "sev_error", tone: "danger"},
            2: {k: "warning", label: "Warning", c: "var(--tb-warning)", ic: "sev_warning", tone: "warning"},
            1: {k: "info", label: "Info", c: "var(--tb-info)", ic: "sev_info", tone: "info"}};
/* The design system's severity marks: an icon before the word, and on phones the icon alone (tb-sev__word keeps
   the word for screen readers). */
function sevBadge(sev) {
  return h("span", {"class": "hbadge tb-badge--severity", title: sev.label}, [icon(sev.ic, 14, "tb-icon"), h("span", {"class": "tb-sev__word"}, sev.label)]);
}
function sevCounts(counts) {
  return h("span", {"class": "tb-sevcounts"}, [3, 2, 1].filter(function (k) { return counts[k]; }).map(function (k) {
    var words = plural(counts[k], HSEV[k].label.toLowerCase(), HSEV[k].label.toLowerCase() + (k === 1 ? "" : "s"));
    return h("span", {"class": "tb-sevcount tb-sevcount--" + HSEV[k].tone, title: words},
      [icon(HSEV[k].ic, 14, "tb-icon"), String(counts[k]), h("span", {"class": "tb-sev__word"}, words.slice(String(counts[k]).length))]);
  }));
}
var HKIND_ICON = {relationship: "relationship", model: "ws_model", role: "key", partition: "query",
                  tablePermission: "filter", perspective: "ui_eye", dataSource: "db", calculationItem: "calcitem",
                  hierarchy: "v_tree", table: "table", column: "column", measure: "measure"};
state.hSev = new Set();
/* The Model view's outline row for a node id: its type, hidden flag and DAX or M. */
var OUTLINE_BY_ID = null;
function outlineFor(id) {
  if (!OUTLINE_BY_ID) {
    OUTLINE_BY_ID = new Map();
    (D.meta.models || []).forEach(function (m) {
      (m.outline || []).forEach(function (o) { if (o.id && !OUTLINE_BY_ID.has(o.id)) OUTLINE_BY_ID.set(o.id, o); });
    });
  }
  return id ? OUTLINE_BY_ID.get(id) || null : null;
}
/* A finding's item: name, its table, chips for the note, and on the right the
   same DAX or M and Lineage buttons as the Model view. */
function healthCard(it, inTable) {
  var n = it.id ? byId.get(it.id) : null, o = outlineFor(it.id);
  var table = it.kind === "tablePermission" ? "table permission on " + it.table : (it.table || (n && n.table) || "");
  if (inTable) table = "";                              // it is listed under its table
  var chips = (inTable ? "" : it.note || "").split(" · ").map(function (s) { return s.trim(); }).filter(Boolean);
  if (o && /^calculated/.test(o.t || "") && !chips.some(function (c) { return /calculated/.test(c); })) chips.push("calculated");
  var hidden = !!((n && n.hidden) || (o && o.h));
  var label = (n && n.label) || it.label;
  var card = h("div", {"class": "card fcard hrow" + (n ? " " + typeCls(n) : ""), style: n ? null : "--c:var(--page)",
                       title: [label, table].concat(chips).filter(Boolean).join(" · ")}, [
    h("span", {"class": "bar"}),
    n ? icon(iconName(n), 16, typeCls(n)) : icon(HKIND_ICON[it.kind] || "v_generic", 16),
    h("span", {"class": "fname" + (hidden ? " hid" : "")}, label),
    table ? h("span", {"class": "htbl"}, table) : null,
    chips.map(function (c) { return h("span", {"class": c.length > 40 ? "hnote" : "hchip"}, c); }),
    h("span", {"class": "macts"}, [
      o && o.x ? h("button", {"class": "mcodebtn", type: "button", title: "Show the " + o.l + " expression"}, o.l) : null,
      n ? h("button", {"class": "mlin", type: "button", "data-go-id": it.id, title: "Show in lineage",
                       "aria-label": "Show " + label + " in the lineage map"}, icon("nav_lineage", 14)) : null
    ])
  ]);
  if (!(o && o.x)) return card;
  return [card, codeBlock(o.x, o.l === "DAX" ? "dax" : "m", {"class": "mcode", hidden: true})];
}
/* The rule's page on trailsbi.com. The address has the rule's ID in it and nothing from the project;
   rules.py makes the same one. It opens when it's clicked, and only then: the page itself loads nothing. */
function ruleUrl(id) {
  return "https://trailsbi.com/rules/" + id.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") + "/";
}
function ruleLink(r, cls, text, label) {
  return h("a", {"class": cls, href: ruleUrl(r.id), target: "_blank", rel: "noopener noreferrer", "aria-label": label || null,
                 title: "Opens this rule's page on trailsbi.com"}, text);
}
/* The rule's page as a small icon, with the other actions of a row. */
function fixIcon(r) {
  // A wrench, like the row's other actions: it shows on hover, or always when View options turns hover off.
  var a = ruleLink(r, "mfix", icon("ui_fix", 14), "How to fix it: " + r.name);
  a.title = "How to fix it (opens this rule's page on trailsbi.com)";
  return h("span", {"class": "macts"}, a);
}
/* A rule row: the design system's rule row part (board P05), as a <details> so it opens without script. */
function healthRule(r) {
  var sev = HSEV[r.severity], n = r.items.length, LIMIT = 100;
  return h("details", {"class": "tb-rule sev-" + sev.k, "data-sev": r.severity}, [
    h("summary", {"class": "tb-rule__head"}, [
      icon("ui_chev", 14, "tb-icon tb-subtle tb-chev--auto"),
      h("span", {"class": "tb-badge tb-badge--severity tb-badge--" + sev.tone, title: sev.label},
        [icon(sev.ic, 14, "tb-icon"), h("span", {"class": "tb-sev__word"}, sev.label)]),
      // The name and its "lineage check" tag go together, so on a phone the tag sits under the name and the
      // row keeps one line of controls: chevron, icon, name, count and wrench.
      h("span", {"class": "tb-rule__label"}, [h("span", {"class": "tb-rule__name"}, r.name),
        r.source === "lineage" ? h("span", {"class": "tb-tag", title: "Check from this tool, not the BPA rule set"}, "lineage check") : null]),
      h("span", {"class": "tb-rule__count"}, n),
      fixLink(r)
    ]),
    h("div", {"class": "tb-rule__body"}, [
      h("p", {"class": "tb-subtle tb-rule__desc"}, r.desc),
      h("div", {"class": "pcards"}, [
        r.items.slice(0, LIMIT).map(function (it) { return healthCard(it); }),
        n > LIMIT ? h("p", {"class": "muted"}, "… and " + (n - LIMIT) + " more.") : null
      ])
    ])
  ]);
}
/* The rule row's wrench: the design system's row action (tb-act), shown on hover or when View options says so. */
function fixLink(r) {
  var a = ruleLink(r, "tb-act", icon("ui_fix", 14, "tb-icon"), "How to fix it: " + r.name);
  a.title = "How to fix it (opens this rule's page on trailsbi.com)";
  return a;
}
function syncFilterBar() {
  var bar = $("filterBar"), e = state.issueEntity, tab = openTab();
  var show = !!e && (tab === "health" || tab === "ai");
  bar.hidden = !show;
  fill(bar, show ? [
    h("span", null, ["Showing findings for ", h("b", null, e.label),
                     e.kind ? [" ", h("span", {"class": "muted"}, entityWhere(e))] : null]),
    h("button", {"class": "hclear"}, "Clear")
  ] : null);
}
function syncRailFilter() {
  var on = !!state.issueEntity;
  document.querySelectorAll('.rail button[data-tab="health"] .rail-filter, .rail button[data-tab="ai"] .rail-filter')
    .forEach(function (el) {
      el.hidden = !on;
      el.title = on ? "Filtered to " + state.issueEntity.label : "";
    });
}
/* The search looks at a rule's name, and at an item's name, its table and its model or report. */
function issueMatches(q, it) {
  return !q || [it.label, it.table, itemOwner(it)].some(function (s) { return !!s && s.toLowerCase().indexOf(q) >= 0; });
}
/* The name of the semantic model a finding is in, or of the report when it has no model. */
function itemOwner(it) {
  var n = it.id ? byId.get(it.id) : null, key = it.mkey || (n && n.mkey), rep = REPORT_BY_KEY.get(it.rkey || (n && n.rkey));
  if (key && MODEL_BY_KEY.has(key)) return MODEL_BY_KEY.get(key).name;
  return rep ? rep.name : (n && n.extmodel) || "";
}
/* The findings by what they are about: [{key, count, tables: [{name, counts, own, items}]}]. `own` is
   what the table itself breaks, `items` each column, measure or other part with its findings. The most
   findings come first, after what belongs to no table. */
function byItem(rules, ownerOf) {
  var groups = new Map();
  var worst = function (list) { list.sort(function (a, b) { return b.rule.severity - a.rule.severity; }); return list; };
  rules.forEach(function (r) {
    r.items.forEach(function (it) {
      var key = ownerOf(it), g = groups.get(key);
      if (!g) groups.set(key, g = {key: key, count: 0, tables: new Map()});
      var ofTable = it.kind === "partition" || it.kind === "table" || /^t:/.test(it.id || "");
      var name = ofTable && it.kind !== "partition" ? it.label : it.table || "", t = g.tables.get(name);
      if (!t) g.tables.set(name, t = {name: name, counts: {1: 0, 2: 0, 3: 0}, own: [], items: new Map(), it: null});
      var x = {rule: r, it: it};
      g.count++; t.counts[r.severity]++;
      if (ofTable) { t.own.push(x); return; }
      var id = it.id || (it.kind || "") + "|" + it.label, i = t.items.get(id);
      if (!i) t.items.set(id, i = {it: it, found: []});
      i.found.push(x);
    });
  });
  var total = function (t) { return t.counts[1] + t.counts[2] + t.counts[3]; };
  return Array.from(groups.values()).map(function (g) {
    return {key: g.key, count: g.count, tables: Array.from(g.tables.values()).map(function (t) {
      return {name: t.name, counts: t.counts, own: worst(t.own), items: Array.from(t.items.values()).map(function (i) {
        return {it: i.it, found: worst(i.found)};
      }).sort(function (a, b) {
        return b.found[0].rule.severity - a.found[0].rule.severity || b.found.length - a.found.length || a.it.label.localeCompare(b.it.label);
      })};
    }).sort(function (a, b) { return (a.name ? 1 : 0) - (b.name ? 1 : 0) || total(b) - total(a) || a.name.localeCompare(b.name); })};
  });
}
function sevPills(counts) {
  return h("span", {"class": "hpills"}, [3, 2, 1].filter(function (k) { return counts[k]; }).map(function (k) {
    var word = HSEV[k].label.toLowerCase();
    return h("span", {"class": "hpill", style: "--c:" + HSEV[k].c, title: counts[k] + " " + word + (k === 1 || counts[k] === 1 ? "" : "s")},
      [icon(HSEV[k].ic, 12, "tb-icon"), String(counts[k])]);
  }));
}
function itemFindings(found) {
  return found.map(function (x) {
    return h("div", {"class": "hfind sev-" + HSEV[x.rule.severity].k, style: "--c:" + HSEV[x.rule.severity].c}, [
      sevBadge(HSEV[x.rule.severity]), h("span", {"class": "hftxt", title: x.rule.desc}, x.rule.name),
      x.it.note ? h("span", {"class": "muted hfnote", title: x.it.note}, x.it.note) : null, fixIcon(x.rule)
    ]);
  });
}
/* One table's row. What is in it is drawn when it opens: a big model has thousands of findings. */
function itemTable(t, openKey, open) {
  var body = h("div", {"class": "hbody"}), drawn = false;
  var draw = function () {
    if (drawn) return;
    drawn = true;
    fill(body, [
      t.own.length ? h("div", {"class": "hitem"}, [h("p", {"class": "hself"}, "The table itself"), itemFindings(t.own)]) : null,
      t.items.map(function (i) { return h("div", {"class": "hitem"}, [healthCard(i.it, true), itemFindings(i.found)]); })
    ]);
  };
  var d = h("details", {"class": "hrule htable"}, [
    h("summary", {"class": "card", style: "--c:var(--table)",           // the count also in the title, for phones
                  title: t.items.length ? plural(t.items.length, "item", "items") : null}, [
      h("span", {"class": "bar"}), icon(t.name ? "table" : "ws_model", 16, t.name ? "t-table" : "k-model"),
      h("span", {"class": "hname"}, t.name || "The model itself"),
      t.items.length ? h("span", {"class": "muted hmeta"}, plural(t.items.length, "item", "items")) : null, sevPills(t.counts)
    ]), body
  ]);
  if (open || state.openTables.has(openKey)) { draw(); d.open = true; }
  d.addEventListener("toggle", function () {
    if (d.open) { draw(); state.openTables.add(openKey); } else state.openTables.delete(openKey);
  });
  return d;
}
function itemSections(docId, rules) {
  var groups = byItem(rules, itemOwner);
  var few = !!state.query && groups.reduce(function (n, g) { return n + g.tables.length; }, 0) <= 5;
  return groups.map(function (g) {
    var tables = g.tables.filter(function (t) { return t.name; }).length;
    return h("section", {"class": "rep hcat"}, [
      h("button", {"class": "rep-h", "aria-expanded": "true"}, [
        icon("ws_model", 20, "k-model"), g.key || "Other",
        h("span", {"class": "muted"}, plural(g.count, "finding", "findings") + (tables ? " in " + plural(tables, "table", "tables") : "")),
        h("span", {"class": "rep-chev"})
      ]),
      h("div", {"class": "hbodywrap"}, g.tables.map(function (t) {
        return itemTable(t, docId + "\u241f" + g.key + "\u241f" + t.name, few || !!state.issueEntity);
      }))
    ]);
  });
}
state.ruleView = "rule";                                 // or "item"
state.ruleHits = {};                                     // findings the search matches, by view
state.openTables = new Set();
function setRuleView(v) {
  state.ruleView = v;
  [["rvRule", "rule"], ["rvItem", "item"]].forEach(function (x) {
    $(x[0]).classList.toggle("on", v === x[1]);
    $(x[0]).setAttribute("aria-pressed", String(v === x[1]));
  });
  buildHealth();
  buildAI();
}
$("rvRule").addEventListener("click", function () { setRuleView("rule"); });
$("rvItem").addEventListener("click", function () { setRuleView("item"); });
/* Enter in the search box: the next rule or table that has a match. */
function nextRuleHit() {
  var rows = document.querySelectorAll("#tab-" + openTab() + " details.hrule, #tab-" + openTab() + " details.tb-rule");
  if (!rows.length || !state.query) return;
  state.hitIdx = (state.hitIdx + 1) % rows.length;
  var head = rows[state.hitIdx].querySelector("summary");   // not the whole row: an open one can be longer than the screen
  head.scrollIntoView({block: "center"});
  head.classList.add("hit", "tb-hit");
  setTimeout(function () { head.classList.remove("hit", "tb-hit"); }, 1200);
}
function ruleItemsInView(r) {
  return r.items.filter(function (it) {
    if (state.issueEntity && it.id !== state.issueEntity.id) return false;
    if (!scopeKeepsItem(it)) return false;
    return true;
  });
}
/* How a tile's count changed since the last saved run of this project and selection (the design system's
   tb-kpi__change), or null: on a first run, with --no-save, or when a scope, search or filter narrows what the
   tile counts (its number then differs from the whole run's). kind: "problem" (errors and warnings: up is worse),
   "score" (readiness points: up is better), anything else stays gray. */
function lastRunChange(group, key, shown, kind) {
  var L = D.meta.lastRun;
  if (!L || !L.then || !L.now || !L.then[group] || !L.now[group]) return null;
  var was = L.then[group][key], now = L.now[group][key];
  if (was == null || now == null || now !== shown) return null;
  var d = now - was, n = Math.abs(d), txt, tone = "";
  if (!d) txt = "Same as last run";
  else if (kind === "score") txt = n + (n === 1 ? " point " : " points ") + (d > 0 ? "up" : "down") + " since last run";
  else txt = n + (d > 0 ? " more" : " fewer") + " than last run";
  if (d && kind === "problem") tone = d > 0 ? " tb-kpi__change--worse" : " tb-kpi__change--better";
  if (d && kind === "score") tone = d > 0 ? " tb-kpi__change--better" : " tb-kpi__change--worse";
  return h("span", {"class": "tb-kpi__change hchange" + tone, title: "Since run " + L.number + ", " + L.when}, txt);
}
function buildRuleView(docId, rules, cats, sevSet, withScore, catNotes) {
  syncRuleNav(docId, rules, withScore);
  rules = rules.filter(function (r) { return r.checked; }).map(function (r) {
    var kept = ruleItemsInView(r);
    return kept.length === r.items.length ? r : Object.assign({}, r, {items: kept});
  });
  var tally = {1: 0, 2: 0, 3: 0}, passed = 0, scored = 0, scoredPassed = 0, q = state.query;
  var area = docId === "aiDoc" ? "ai" : "health";
  rules.forEach(function (r) {
    if (!r.items.length) passed++;
    if (r.scored === false) return;
    scored++;
    if (!r.items.length) scoredPassed++;
  });
  // The search comes after the score and the rules passed: it changes what is listed, not how the model does
  var named = function (r) { return !!q && r.name.toLowerCase().indexOf(q) >= 0; };
  var passing = rules.filter(function (r) { return !r.items.length && (!q || named(r)); });
  if (q) rules = rules.map(function (r) {
    return named(r) ? r : Object.assign({}, r, {items: r.items.filter(function (it) { return issueMatches(q, it); })});
  });
  rules.forEach(function (r) { tally[r.severity] += r.items.length; });
  state.ruleHits[docId === "aiDoc" ? "ai" : "health"] = tally[1] + tally[2] + tally[3];
  var cols = (withScore ? 1 : 0) + 3 + (state.issueEntity ? 0 : 1);
  var stats = [];
  if (withScore) {
    var score = scored ? Math.round(100 * scoredPassed / scored) : 0;
    var sc = score >= 75 ? "var(--tb-success)" : score >= 50 ? "var(--tb-warning)" : "var(--tb-danger)";
    // The AI readiness board's gauge: a ring that fills to the score, then the number and its label.
    var ring = sg("svg", {"class": "hring", width: 56, height: 56, viewBox: "0 0 56 56", "aria-hidden": "true"}, [
      sg("circle", {"class": "hring-track", cx: 28, cy: 28, r: 23}),
      sg("circle", {"class": "hring-fill", cx: 28, cy: 28, r: 23, pathLength: 100,
                    "stroke-dasharray": score + " 100", transform: "rotate(-90 28 28)"})]);
    stats.push(h("div", {"class": "hstat card plain hscore", "data-k": "score", style: "--c:" + sc,
                         title: "Share of scored rules with no findings. It checks how the model is set up, not whether Copilot answers correctly."},
      [h("span", {"class": "bar"}), ring, h("span", {"class": "hstat-t"}, [h("b", null, score + "%"), h("small", null, "structural readiness"),
        lastRunChange("ai", "score", score, "score")]),
       // Its help sits behind an info icon in the tile's corner (the design system's tb-kpi__hint), shown under the tiles.
       catNotes && catNotes[""] ? h("button", {"class": "tb-hint tb-kpi__hint hscore-hint", type: "button", "aria-expanded": String(!!state.aiHint),
         "aria-controls": "aiScoreHint", "aria-label": "About structural readiness", title: "About structural readiness"}, icon("ui_info", 14, "tb-icon")) : null]));
  }
  [[3, "error"], [2, "warning"], [1, "info"]].forEach(function (x) {
    var sv = HSEV[x[0]], n = tally[x[0]];
    stats.push(h("button", {"class": "hstat card" + (sevSet.has(x[0]) ? " on" : "") + (n ? "" : " zero"), "data-sev": x[0], "data-k": x[1], style: "--c:" + sv.c},
      [h("span", {"class": "bar"}), h("b", null, n), h("small", {"class": "tb-kpi__label", title: plural(n, x[1], x[1] + (x[0] === 1 ? "" : "s"))},
        [icon(sv.ic, 14, "tb-icon"), h("span", {"class": "tb-sev__word"}, x[1] + (x[0] === 1 || n === 1 ? "" : "s"))]),
       lastRunChange(area, x[1], n, x[0] === 1 ? "" : "problem")]));
  });
  if (!state.issueEntity)
    stats.push(h("div", {"class": "hstat card plain", "data-k": "pass", style: "--c:var(--column)"},
      [h("span", {"class": "bar"}), h("b", null, passed), h("small", {"class": "tb-kpi__label", title: plural(passed, "rule", "rules") + " passed"},
        [icon("sev_pass", 14, "tb-icon"), h("span", {"class": "tb-sev__word"}, "rule" + (passed === 1 ? "" : "s") + " passed")]),
       lastRunChange(area, "pass", passed, "")]));
  var out = [h("div", {"class": "hstats", style: "grid-template-columns:repeat(" + cols + ",minmax(0,1fr))"}, stats)];
  if (withScore && catNotes && catNotes[""]) out.push(h("p", {"class": "tb-hint__text hscore-note", id: "aiScoreHint", hidden: !state.aiHint}, catNotes[""]));
  if (state.ruleView === "item") {
    out = out.concat(itemSections(docId, rules.filter(function (r) { return !sevSet.size || sevSet.has(r.severity); })));
  } else cats.forEach(function (cat) {
    var inCat = rules.filter(function (r) { return r.category === cat; });
    if (!inCat.length) return;
    var failing = inCat.filter(function (r) { return r.items.length && (!sevSet.size || sevSet.has(r.severity)); })
                       .sort(function (a, b) { return b.severity - a.severity || b.items.length - a.items.length; });
    var ok = passing.filter(function (r) { return r.category === cat; });
    var filtering = !!state.issueEntity || sevSet.size > 0;
    if ((filtering || q) && !failing.length && (filtering || !ok.length)) return;   // only show what matches
    var counts = {1: 0, 2: 0, 3: 0};
    failing.forEach(function (r) { counts[r.severity] += r.items.length; });
    var noteId = "catHint-" + docId + "-" + cat.replace(/\W+/g, "-"), noteOpen = !!(state.catHints && state.catHints[noteId]);
    // Areas keep their fixed order; an area with no findings starts folded (1 Jan 2027).
    var fold = !failing.length && !q;
    var head = h("button", {"class": "rep-h", "aria-expanded": String(!fold)}, [
      cat,
      failing.length ? sevCounts(counts) : h("span", {"class": "muted"}, "No findings"),
      h("span", {"class": "rep-chev"})
    ]);
    out.push(h("section", {"class": "rep hcat" + (fold ? " collapsed" : "")}, [
      // A category's own help (AI readiness's Descriptions) sits behind an info icon beside its heading
      // (the design system's tb-sechead with a tb-hint), shown under the heading on tap.
      catNotes && catNotes[cat] ? h("div", {"class": "tb-sechead hcat-head"}, [head,
        h("button", {"class": "tb-hint hcat-hint", type: "button", "aria-expanded": String(noteOpen), "aria-controls": noteId,
                     "aria-label": "About " + cat, title: "About " + cat}, icon("ui_info", 14, "tb-icon"))]) : head,
      h("div", {"class": "hbodywrap"}, [
        catNotes && catNotes[cat] ? h("p", {"class": "tb-hint__text hcat-note", id: noteId, hidden: !noteOpen}, catNotes[cat]) : null,
        failing.map(healthRule),
        ok.length && !filtering ? h("details", {"class": "hpass", open: !!q}, [
          h("summary", null, ok.length + " rule" + (ok.length === 1 ? "" : "s") + " passed"),
          h("ul", null, ok.map(function (r) { return h("li", null, [h("span", {"class": "hok"}, "✓"), ruleLink(r, "hpname", r.name)]); }))
        ]) : null
      ])
    ]));
  });
  if (q && !out.some(function (el) { return el.tagName === "SECTION"; }))
    out.push(h("p", {"class": "muted pnote"}, "No finding matches “" + $("q").value.trim() + "”."));
  fill($(docId), out);
  syncRailFilter();
  syncFilterBar();
}
/* The sidebar's count: Health's errors, or AI readiness's score, for what the scope keeps. A filter to one
   item or a search changes what the view lists, not these. */
function syncRuleNav(docId, rules, withScore) {
  var errors = 0, scored = 0, scoredPassed = 0;
  rules.forEach(function (r) {
    if (!r.checked) return;
    var n = r.items.filter(function (it) { return scopeKeepsItem(it); }).length;
    if (r.severity === 3) errors += n;
    if (r.scored === false) return;
    scored++;
    if (!n) scoredPassed++;
  });
  if (docId === "aiDoc") syncNavCount("navAi", withScore && scored ? Math.round(100 * scoredPassed / scored) + "%" : "");
  else syncNavCount("navHealth", errors ? String(errors) : "");
  var b = document.querySelector('.rail button[data-tab="' + (docId === "aiDoc" ? "ai" : "health") + '"]');
  if (b) b.title = docId === "aiDoc" ? (withScore && scored ? "AI readiness: " + Math.round(100 * scoredPassed / scored) + "% structural readiness" : "AI readiness")
                                     : (errors ? "Health: " + plural(errors, "error", "errors") : "Health");
}
function buildHealth() {
  buildRuleView("healthDoc", D.health || [], HCATS, state.hSev, false);
}
// Microsoft's order: fix the model, then the AI data schema, verified answers, AI instructions, descriptions.
var AICATS = ["Foundation", "Naming", "AI data schema", "Verified answers", "AI instructions", "Descriptions"];
var AINOTES = {
  "": "Structural readiness: whether the model and its Prep data for AI files are set up the way Microsoft " +
      "recommends. It doesn't test Copilot's answers, so try real questions in the Power BI service before release. " +
      "Approved for Copilot is set in the service and isn't in the project files.",
  "Descriptions": "Not in the score. Copilot uses descriptions for DAX queries and search, not to answer questions " +
      "about the semantic model; Microsoft says they will matter more in future."
};
state.aiSev = new Set();
function buildAI() {
  var ai = D.ai || [];
  // With no semantic model in the project, only the report measures are checked: no score.
  var modelChecked = ai.some(function (r) { return r.checked && r.id !== "AI_REPORT_MEASURES"; });
  buildRuleView("aiDoc", ai, AICATS, state.aiSev, modelChecked, AINOTES);
  if (!modelChecked && ai.some(function (r) { return r.checked; }))
    $("aiDoc").insertBefore(h("p", {"class": "muted pnote"}, "The semantic model is not in this project, so only the " +
      "measures the reports add were checked. Scan the model's project too for a structural readiness score."), $("aiDoc").firstChild);
}
function ruleViewClick(sevSet, rebuild) { return function (e) {
  var lin = e.target.closest && e.target.closest(".hrow .mlin");
  if (lin) { go(lin.getAttribute("data-go-id")); return; }
  var cb = e.target.closest && e.target.closest(".hrow .mcodebtn");
  if (cb) {
    var pre = cb.closest(".hrow").nextElementSibling;
    if (pre && pre.classList.contains("mcode")) { pre.hidden = !pre.hidden; cb.classList.toggle("on", !pre.hidden); }
    return;
  }
  if (e.target.closest && e.target.closest(".hclear")) {
    state.issueEntity = null;
    buildHealth();
    buildAI();
    return;
  }
  var st = e.target.closest && e.target.closest("button.hstat");
  if (st) {
    var k = +st.getAttribute("data-sev");
    if (sevSet.has(k)) sevSet.delete(k); else sevSet.add(k);
    rebuild();
    return;
  }
  var hint = e.target.closest && e.target.closest(".hcat-hint");
  if (hint) {
    var id = hint.getAttribute("aria-controls"), open = hint.getAttribute("aria-expanded") !== "true";
    state.catHints = state.catHints || {};
    state.catHints[id] = open;
    hint.setAttribute("aria-expanded", String(open));
    if ($(id)) $(id).hidden = !open;
    return;
  }
  var head = e.target.closest && e.target.closest(".hcat > .rep-h, .hcat > .hcat-head > .rep-h");
  if (head) {
    var sec = head.closest("section"), closed = sec.classList.toggle("collapsed");
    head.setAttribute("aria-expanded", String(!closed));
  }
}; }
$("filterBar").addEventListener("click", function (e) {
  if (e.target.closest && e.target.closest(".hclear")) {
    state.issueEntity = null;
    buildHealth();
    buildAI();
  }
});
$("healthDoc").addEventListener("click", ruleViewClick(state.hSev, function () { buildHealth(); }));
$("aiDoc").addEventListener("click", ruleViewClick(state.aiSev, function () { buildAI(); }));


/* AI readiness: the structural readiness help opens and closes from the info icon in its tile. */
$("aiDoc").addEventListener("click", function (e) {
  var b = e.target.closest && e.target.closest(".hscore-hint");
  if (!b) return;
  e.stopPropagation();
  state.aiHint = b.getAttribute("aria-expanded") !== "true";
  b.setAttribute("aria-expanded", String(state.aiHint));
  if ($("aiScoreHint")) $("aiScoreHint").hidden = !state.aiHint;
});
