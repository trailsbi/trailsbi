/* ---------- filter: what the --filter file left out of the analysis ----------
   Present only when the page was built with a filter. The chip in the toolbar
   opens a summary: the rules, what each matched and everything left out.
   Left-out items never reach the graph; D.meta.filter.out is an outline of them. */
var FILTER = D.meta.filter || null;
var FILTER_SEP = " › ";

/* The report's entry in the outline of what was left out, or null. */
function filterOutFor(rkey) {
  if (!FILTER) return null;
  for (var i = 0; i < FILTER.out.length; i++) if (FILTER.out[i].key === rkey) return FILTER.out[i];
  return null;
}
function filterRuleName(r) {
  return [r.report, r.page, r.visual].filter(function (x) { return x; }).join(FILTER_SEP);
}
function filterMatched(r) {
  var parts = [];
  if (r.reports) parts.push(plural(r.reports, "report", "reports"));
  if (r.pages) parts.push(plural(r.pages, "page", "pages"));
  if (r.visuals) parts.push(plural(r.visuals, "visual", "visuals"));
  if (parts.length) return parts.join(", ");
  return FILTER.part ? "nothing on this page" : "matched nothing";
}
/* Left-out totals: whole reports, whole pages, and visuals (all, and those with data). */
function filterTally() {
  var t = {report: 0, page: 0, visual: 0, data: 0};
  FILTER.out.forEach(function (r) {
    if (r.whole) t.report++;
    r.pages.forEach(function (p) {
      if (p.whole) t.page++;
      t.visual += p.visuals.length;
      p.visuals.forEach(function (v) { if (v.data) t.data++; });
    });
  });
  return t;
}
function filterChipText() {
  return "Filter: " + (FILTER.mode === "include" ? "keep only " : "leave out ") +
    plural(FILTER.rules.length, "rule", "rules");
}
function filterOutList() {
  var items = [];
  FILTER.out.forEach(function (r) {
    if (r.whole) {
      items.push(r.name + " (report, with " + plural(r.pages.length, "page", "pages") + ")");
      return;
    }
    r.pages.forEach(function (p) {
      if (p.whole) items.push(r.name + FILTER_SEP + p.name + " (page, with " + plural(p.visuals.length, "visual", "visuals") + ")");
      else p.visuals.forEach(function (v) { items.push(r.name + FILTER_SEP + p.name + FILTER_SEP + v.label); });
    });
  });
  return items;
}
function buildFilterPop() {
  var left = filterTally(), c = D.meta.counts || {};
  var tally = [["report", "reports analysed", c.report || 0, left.report],
               ["page", "pages analysed", c.page || 0, left.page],
               ["visual", "data visuals analysed", c.visual || 0, left.data]];
  var list = filterOutList();
  fill($("filterBody"), [
    h("p", {"class": "fp-src"}, [FILTER.mode === "include" ? "Keeps only what " : "Leaves out what ",
                                 h("code", null, FILTER.file), " names."]),
    h("div", {"class": "fp-tally"}, tally.map(function (t) {
      return h("div", null, [h("b", null, t[2] + " of " + (t[2] + t[3])), h("span", null, t[1])]);
    })),
    h("div", {"class": "fp-rules"}, FILTER.rules.length ? FILTER.rules.map(function (r) {
      var none = !(r.reports || r.pages || r.visuals);
      return h("div", {"class": "fp-rule" + (none ? " none" : "")}, [
        h("span", {"class": "fp-kind"}, r.kind),
        h("code", null, filterRuleName(r)),
        h("span", {"class": "fp-n"}, filterMatched(r))
      ]);
    }) : h("p", {"class": "muted"}, "The filter has no rules.")),
    list.length ? h("details", {"class": "fp-out"}, [
      h("summary", null, "Everything left out (" + list.length + ")"),
      h("ul", null, list.map(function (x) { return h("li", null, x); }))
    ]) : h("p", {"class": "muted"}, "Nothing was left out."),
    h("p", {"class": "fp-note"}, "Model objects are never filtered, so columns and measures that only left-out items used show in Health as unused.")
  ]);
}
function openFilterPop() {
  var d = $("filterPop");
  buildFilterPop();
  if (d.showModal) d.showModal(); else d.setAttribute("open", "");
  $("filterChip").setAttribute("aria-expanded", "true");
}
if (FILTER) {
  $("filterChip").hidden = false;
  addKids($("filterChip"), [icon("ui_filefilter", 13), h("span", null, filterChipText())]);
  $("filterChip").title = "What the filter " + FILTER.file + " left out of the analysis";
  $("filterChip").setAttribute("aria-expanded", "false");
  $("filterTitle").textContent = FILTER.mode === "include" ? "Kept by the filter" : "Left out by the filter";
  $("filterChip").addEventListener("click", openFilterPop);
  // On phones the chip leaves the toolbar and this compact button sits in the app bar, before search: the filter
  // icon with the number of rules (the design system's tb-appbar__filter). It only exists in a filtered build.
  var top = h("button", {"class": "tb-btn tb-btn--icon tb-appbar__filter", id: "filterTop", type: "button",
                         "aria-haspopup": "dialog", "aria-label": filterChipText(), title: filterChipText()},
              [icon("ui_filefilter", 17), h("span", {"class": "tb-appbar__filtercount", "aria-hidden": "true"}, String(FILTER.rules.length))]);
  $("qOpen").parentNode.insertBefore(top, $("qOpen"));
  top.addEventListener("click", openFilterPop);
  $("filterClose").addEventListener("click", function () { $("filterPop").close(); });
  $("filterPop").addEventListener("click", function (e) { if (e.target === this) this.close(); });
  $("filterPop").addEventListener("close", function () { $("filterChip").setAttribute("aria-expanded", "false"); });
}
/* The line under a report's header in the Reports view. */
function filterReportNote(rkey, keptPages) {
  var o = filterOutFor(rkey);
  if (!o) return null;
  var pages = o.pages.filter(function (p) { return p.whole; }).length;
  var visuals = o.pages.reduce(function (a, p) { return a + (p.whole ? 0 : p.visuals.length); }, 0);
  var parts = [];
  if (pages) parts.push(pages + " of " + (pages + keptPages) + " pages");
  if (visuals) parts.push(plural(visuals, "visual", "visuals"));
  if (!parts.length) return null;
  return h("p", {"class": "rep-filter"}, [icon("ui_filefilter", 13), parts.join(" and ") + " left out by the filter"]);
}
