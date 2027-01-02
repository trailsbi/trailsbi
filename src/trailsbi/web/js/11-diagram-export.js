/* ---------- Export a model diagram as a picture ----------
   The diagram on screen is HTML cards over an SVG of the relationship lines,
   which cannot be saved as one file. The same layout is redrawn here as a
   single self-contained SVG - no CSS variables, no nested <svg>, no external
   fonts - so it opens anywhere and rasterises to PNG without tainting a canvas. */
var DX_FONT = '"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif';
var TRAILS_LOGO_W = 509.0, TRAILS_LOGO_H = 125.0;            // the logo's viewBox; its shapes are ICONS._logo
function dExportMenu() {
  return h("div", {"class": "menu dexport"}, [
    h("button", {"class": "tbtn dexp-btn tb-btn--phone-icon", "aria-haspopup": "true", "aria-expanded": "false",
                 "aria-label": "Export", title: "Save this diagram as a picture"},
      [icon("ui_download", 14), h("span", {"class": "tb-btn__label"}, "Export"), icon("ui_chev", 12, "chev tb-chev")]),
    h("div", {"class": "pop dexp-pop", role: "dialog", "aria-label": "Export diagram", hidden: true}, [
      h("h5", null, "Export diagram"),
      h("label", null, [h("input", {type: "checkbox", "class": "dexp-mask"}), " Hide table and column names"]),
      h("div", {"class": "pop-head"}, [h("button", {"class": "tbtn primary", "data-exp": "png"}, "PNG"),   // dark, as board M06
                                       h("button", {"class": "tbtn", "data-exp": "svg"}, "SVG")])
    ])
  ]);
}
/* Asterisks of the same length, so the drawing keeps its proportions. */
function dxMask(name, on) {
  if (!on) return name;
  var n = Math.max(3, Math.min(String(name || "").length, 18));
  return new Array(n + 1).join("✱");
}
/* Icons go in as plain paths: a nested <svg> is not drawn by every viewer. */
function dxIcon(name, x, y, size, color) {
  return iconG(name, {transform: "translate(" + x + "," + y + ") scale(" + (size / 24) + ")", fill: "none", stroke: color,
                      "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round"});
}
function dxText(cls, x, y, room, text) {
  return sg("text", {"class": cls, x: x, y: y, "data-room": room, "data-full": text}, text);
}
function dxCard(t, p, keys, mask) {
  var accent = t.k === "calc" ? "#a86a12" : t.k === "calcgroup" ? "#b4532a" : "#1f5fa8";
  var rows = t.cols.filter(function (f) { return keys[t.n + "\u241e" + f.n]; });
  var w = p.w, ht = p.h, r = 6;
  var kids = [
    // body, rounded on the right only, with the 4px accent bar down the left
    sg("path", {d: "M0,0H" + (w - r) + "a" + r + "," + r + " 0 0 1 " + r + "," + r + "V" + (ht - r) + "a" + r + "," + r +
                   " 0 0 1 " + (-r) + "," + r + "H0Z", fill: "#ffffff", stroke: "#dde3e9"}),
    sg("path", {d: "M0,0h4v" + ht + "h-4Z", fill: accent}),
    sg("path", {d: "M4,0H" + (w - r) + "a" + r + "," + r + " 0 0 1 " + r + "," + r + "V" + DHEAD + "H4Z", fill: "#f8fafb"}),
    sg("path", {d: "M4," + DHEAD + "H" + w, stroke: "#e8ecf0"}),
    dxIcon(dTableIcon(t), 12, (DHEAD - 16) / 2, 16, accent),
    dxText("dx-h" + (t.h ? " dx-hid" : ""), 36, DHEAD / 2 + 4, w - 46, dxMask(t.n, mask))
  ];
  rows.forEach(function (f, i) {
    var y = DHEAD + 4 + i * DROW;
    kids.push(dxIcon(f.calc ? "calccolumn" : "column", 10, y + (DROW - 13) / 2, 13, f.calc ? "#a86a12" : "#2f7f96"),
              dxText("dx-f" + (f.h ? " dx-hid" : ""), 29, y + DROW / 2 + 4, w - 29 - 26, dxMask(f.n, mask)),
              dxIcon("key", w - 22, y + (DROW - 12) / 2, 12, "#5c6a78"));
  });
  return sg("g", {transform: "translate(" + p.x + "," + p.y + ")"}, kids);
}
var DX_STYLE = "svg{font-family:" + DX_FONT + "}text{fill:#13203B}" +
  ".dx-t{font-size:14px;font-weight:600}.dx-s{font-size:12px;fill:#5c6a78}" +
  ".dx-h{font-size:13px;font-weight:700}.dx-f{font-size:12px}" +
  ".dx-hid{fill:#5c6a78;font-style:italic}" +
  ".line{fill:none;stroke:#8795a3;stroke-width:1.6}.inactive .line{stroke-dasharray:5 4}" +
  ".dmark rect,.darrow rect{fill:#f4f6f8;stroke:#cfd7df}" +
  ".darrow path{fill:#13203B;stroke:none}" +
  ".dmark text{font-weight:700;fill:#13203B;text-anchor:middle;dominant-baseline:middle}" +
  ".dmark text.one{font-size:12px}.dmark text.many{font-size:19px}";
/* The exported picture as an <svg> element. It is always drawn light, whatever the page theme. */
function diagramSvg(m, mask) {
  var V = mdVisible(m), L = layoutDiagramFit(V), keys = dRelKeys(V);
  var slots = dSlots(V.rels, L.pos);
  var paths = V.rels.map(function (r, i) { return dRelPath(slots[i]); });
  var segs = dSegPoints(paths);
  dBadges(paths, slots);
  dNudgeChips(paths, segs);
  var chips = dChipPoints(paths);
  var pad = 16, head = 34, foot = 18;                  // the credit line sits in the footer
  var W = dCanvasW(L, paths) + pad * 2, H = dCanvasH(L, paths) + pad * 2 + head + foot;
  var title = (mask ? "Semantic model" : m.name) + "  ·  " +
              plural(V.tables.length, "table", "tables") + "  ·  " +
              plural(V.rels.length, "relationship", "relationships");
  /* Every shared diagram says where it came from. */
  var lh = 15, lk = lh / TRAILS_LOGO_H, lw = TRAILS_LOGO_W * lk, lx = W - pad - lw;
  var layer = dRelLayer(V, paths, slots, chips, segs, false);
  var svgEl = sg("svg", {width: W, height: H, viewBox: "0 0 " + W + " " + H}, [
    sg("style", null, DX_STYLE),
    sg("rect", {width: W, height: H, fill: "#eef1f4"}),
    sg("text", {"class": "dx-t", x: pad, y: 21}, title),
    sg("a", {href: "https://trailsbi.com", target: "_blank"}, [
      sg("title", null, "TrailsBI Lineage · trailsbi.com"),
      sg("text", {"class": "dx-s", x: lx - 6, y: H - 9, "text-anchor": "end"}, "Generated by"),
      iconG("_logo", {transform: "translate(" + lx + "," + (H - 8 - lh + 1) + ") scale(" + lk.toFixed(4) + ")"})
    ]),
    sg("g", {transform: "translate(" + pad + "," + (pad + head) + ")"}, [
      layer.lines, layer.bars,
      V.tables.map(function (t) { var p = L.pos[t.n]; return p ? dxCard(t, p, keys, mask) : null; })
    ])
  ]);
  return {el: svgEl, w: W, h: H};
}
/* Text is trimmed by measuring it, the same way the cards on screen are, so the
   picture has to be laid out for a moment before it is saved. */
function diagramSvgFitted(m, mask) {
  var out = diagramSvg(m, mask);
  var host = h("div", {style: "position:absolute;left:-99999px;top:0;width:" + out.w + "px"}, out.el);
  document.body.appendChild(host);
  var el = out.el;
  try { fitCardLines(el); } catch (e) {}
  el.querySelectorAll("text[data-room]").forEach(function (t) {
    t.removeAttribute("data-room");
    t.removeAttribute("data-full");
  });
  var text = new XMLSerializer().serializeToString(el);
  host.remove();
  return {svg: '<?xml version="1.0" encoding="UTF-8"?>\n' + text, w: out.w, h: out.h};
}
/* A short message at the foot of the window, for the few things that go wrong
   quietly - an export that had to change format, say. */
var toastT = null;
function toast(msg) {
  var el = $("toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "toast";
    el.setAttribute("role", "status");
    document.body.appendChild(el);
  }
  el.textContent = msg;
  el.hidden = false;
  el.classList.remove("out");
  clearTimeout(toastT);
  toastT = setTimeout(function () {
    el.classList.add("out");
    setTimeout(function () { el.hidden = true; }, 300);
  }, 6000);
}
/* Whether the page can hand the viewer a file. Inside the Power BI visual it can't: the
   visual's import sets this to false, which hides Cleanup (its point is saving a file). */
var CAN_DOWNLOAD = true;
function dxDownload(name, blob) {
  var url = URL.createObjectURL(blob), a = document.createElement("a");
  a.href = url; a.download = name; a.style.display = "none";
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
}
function dxName(m, mask, ext) {
  var base = mask ? "semantic model diagram (names hidden)" : m.name + " diagram";
  return base.replace(/[\\/:*?"<>|]+/g, "-") + "." + ext;
}
function exportDiagram(m, mask, kind) {
  var out = diagramSvgFitted(m, mask);
  if (kind === "svg") {
    dxDownload(dxName(m, mask, "svg"), new Blob([out.svg], {type: "image/svg+xml;charset=utf-8"}));
    return;
  }
  /* Rasterise. A big diagram runs into two browser limits: a data: URL long
     enough to carry the markup, and the canvas itself - no side over DXMAX and
     no more than DXAREA pixels in all. The source goes through a blob URL, which
     has no length limit, and the scale drops until the bitmap fits. */
  var DXMAX = 16384, DXAREA = 64e6;
  var scale = 2;
  var fit = function () {
    var s = Math.min(scale, DXMAX / out.w, DXMAX / out.h,
                     Math.sqrt(DXAREA / (out.w * out.h)));
    return s > 0 ? s : 1;
  };
  var url = URL.createObjectURL(new Blob([out.svg], {type: "image/svg+xml;charset=utf-8"}));
  var done = false;
  var giveUp = function (why) {               // fall back to the vector file
    if (done) return;
    done = true;
    URL.revokeObjectURL(url);
    dxDownload(dxName(m, mask, "svg"), new Blob([out.svg], {type: "image/svg+xml;charset=utf-8"}));
    toast("This diagram is too large to rasterise here, so it came out as SVG" +
          (why ? " (" + why + ")" : "") + ".");
  };
  var img = new Image();
  img.onload = function () {
    if (done) return;
    var s = fit();
    try {
      var cv = document.createElement("canvas");
      cv.width = Math.max(1, Math.round(out.w * s));
      cv.height = Math.max(1, Math.round(out.h * s));
      var ctx = cv.getContext("2d");
      if (!ctx) return giveUp("no 2d context");
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, cv.width, cv.height);
      ctx.drawImage(img, 0, 0, cv.width, cv.height);
      if (!cv.toBlob) return giveUp("no canvas encoder");
      cv.toBlob(function (b) {
        if (done) return;
        if (!b) return giveUp("the bitmap is over this browser's limit");
        done = true;
        URL.revokeObjectURL(url);
        dxDownload(dxName(m, mask, "png"), b);
        if (s < 1) toast("This diagram is wider than a PNG can be, so it was saved at " +
                         Math.round(s * 100) + "% - the SVG keeps every detail.");
      }, "image/png");
    } catch (e) { giveUp(e && e.message); }
  };
  img.onerror = function () { giveUp("the image would not load"); };
  setTimeout(function () { giveUp("it timed out"); }, 20000);
  img.src = url;
}
$("mdDiagram").addEventListener("click", function (e) {
  var btn = e.target.closest && e.target.closest(".dexp-btn");
  if (btn) {
    e.stopPropagation();
    var pop = btn.parentNode.querySelector(".dexp-pop"), open = pop.hidden;
    closeMenus();
    pop.hidden = !open;
    btn.setAttribute("aria-expanded", String(open));
    return;
  }
  var pop = e.target.closest && e.target.closest(".dexp-pop");
  if (!pop) return;
  e.stopPropagation();
  var go = e.target.closest("button[data-exp]");
  if (!go) return;
  var sec = pop.closest("section.dsec");
  var m = (D.meta.models || []).filter(function (x) { return x.key === sec.getAttribute("data-mkey"); })[0];
  if (!m) return;
  exportDiagram(m, pop.querySelector(".dexp-mask").checked, go.getAttribute("data-exp"));
  pop.hidden = true;
  pop.parentNode.querySelector(".dexp-btn").setAttribute("aria-expanded", "false");
});
/* What a diagram table is, for its Details badge: the same words as Lineage and the Model list. */
function dTableKind(t) {
  return t.k === "calcgroup" ? "Calculation group" : t.k === "fieldparam" ? "Field parameter"
       : t.k === "calc" ? "Calculated table" : "Table";
}
/* Side pane: a table's fields, or a relationship's details. */
function mdPanelEmpty() {
  var line = function (dash) {
    return sg("svg", {width: 36, height: 8, "aria-hidden": "true"},
      sg("path", {d: "M2 4H34", "class": "dleg-line", "stroke-dasharray": dash || null}));
  };
  fill($("mdPanel"), [h("h2", null, "Select a table or a relationship."),
    h("p", {"class": "muted"}, "Tables show their columns and measures here. Relationships show both sides, " +
                               "the cardinality, the filter direction and whether they are active."),
    // The Diagram board's legend: what the lines and marks on the diagram mean.
    h("h3", {"class": "dleg-h"}, "Legend"),
    h("div", {"class": "dleg"}, [
      line(), h("span", null, "Active relationship"),
      line("5 4"), h("span", null, "Inactive relationship"),
      h("span", {"class": "dleg-mark"}, "* · 1"), h("span", null, "Many side and one side"),
      h("span", {"class": "dleg-mark"}, icon("key", 14)), h("span", null, "Relationship key")
    ])]);
}
function openMdSide() {
  var side = $("mdSide");
  if (side && side.classList.contains("collapsed") && typeof setSide === "function") setSide(false, true, side);
}
function showDiagramSelection() {
  $("mdDiagram").querySelectorAll(".dcard.sel, .drel.sel").forEach(function (x) { x.classList.remove("sel"); });
  $("mdDiagram").querySelectorAll(".dcard.lit, .drel.lit, .dbar.lit").forEach(function (x) { x.classList.remove("lit"); });
  $("mdDiagram").querySelectorAll(".drel.run, .dbar.run").forEach(function (x) { x.classList.remove("run"); });
  $("mdDiagram").querySelectorAll("section.dsec.tfocus").forEach(function (x) { x.classList.remove("tfocus"); });
  $("mdDiagram").querySelectorAll(".dfield.keyhl").forEach(function (x) { x.classList.remove("keyhl"); });
  var s = state.mdSel;
  if (!s) { mdPanelEmpty(); return; }
  if (s.kind === "table") {
    var m = (D.meta.models || []).filter(function (x) { return x.key === s.mkey; })[0];
    var V = m ? mdVisible(m) : null;
    var t = V && V.tables.filter(function (x) { return x.n === s.name; })[0];
    if (!t) { mdPanelEmpty(); return; }
    var el = $("mdDiagram").querySelector('.dcard[data-t="' + cssq(s.name) + '"][data-m="' + cssq(s.mkey) + '"]');
    if (el) el.classList.add("sel");
    var rels = V.rels.filter(function (r) { return r.f[0] === t.n || r.t[0] === t.n; });
    /* Light up every relationship this table is in - the line, the key column at
       each end, and the card at the far end - and push the rest of the diagram
       back so what it touches reads at a glance. */
    var tsec = el && el.closest("section.dsec");
    if (tsec && rels.length) {
      tsec.classList.add("tfocus");
      V.rels.forEach(function (r, i) {
        if (r.f[0] !== t.n && r.t[0] !== t.n) return;
        var g = tsec.querySelector('.drel[data-r="' + cssq(s.mkey + "|" + V.ridx[i]) + '"]');
        if (g) {
          g.classList.add("lit");
          (g.getAttribute("data-runs") || "").split(" ").forEach(function (id) {
            if (!id) return;
            tsec.querySelectorAll('.dbar[data-run="' + id + '"]')
                .forEach(function (bar) { bar.classList.add("lit"); });
          });
        }
        [[r.f[0], r.f[1]], [r.t[0], r.t[1]]].forEach(function (pair) {
          var f = tsec.querySelector('.dfield[data-t="' + cssq(pair[0]) + '"][data-c="' + cssq(pair[1]) + '"]');
          if (f) f.classList.add("keyhl");
          if (pair[0] === t.n) return;
          var oc = tsec.querySelector('.dcard[data-t="' + cssq(pair[0]) + '"]');
          if (oc) oc.classList.add("lit");
        });
      });
    }
    var colCard = function (c) {
      var nid = fieldId(s.mkey, t.n, c.n);
      return h("div", {"class": "card fcard withacts " + (c.calc ? "t-column s-calculated" : "t-column"), title: c.n}, [
        h("span", {"class": "bar"}), icon(c.calc ? "calccolumn" : "column", 16),
        h("span", {"class": "fname"}, c.n),
        h("small", {"class": "inline dtype"}, [dataTypeLabel(c.dt), c.key ? "Key" : ""].filter(Boolean).join(" · ")),
        h("span", {"class": "facts"}, [
          nid ? h("button", {"class": "fact-btn", "data-go-id": nid, title: "Show in lineage",
                             "aria-label": "Show " + c.n + " in the lineage map"}, icon("nav_lineage", 14)) : null,
          c.calc ? h("button", {"class": "fact-btn", "data-detail-m": s.mkey, "data-detail-t": t.n, "data-detail-c": c.n,
                                title: "Show detail with its DAX", "aria-label": "Show " + c.n + " in the model details"},
                     icon("nav_model", 14)) : null
        ])
      ]);
    };
    fill($("mdPanel"), [
      h("span", {"class": "badge " + (t.k === "calcgroup" ? "t-calcgroup" : "t-table")}, dTableKind(t)),
      h("h2", null, [icon(dTableIcon(t), 20, t.k === "calcgroup" ? "t-calcgroup" : "t-table"), t.n]),
      t.d ? h("p", {"class": "muted"}, t.d) : null,
      // As board M04 (2 Jan 2027): an icon on each heading, the data type at the row's right end, and
      // relationship rows that wrap their names, with the cardinality on the right.
      paneHead("Columns", t.cols.length, "nav_model"),
      h("div", {"class": "pcards"}, t.cols.map(colCard)),
      paneHead("Relationships", rels.length, "relationship"),
      h("div", {"class": "pcards"}, rels.length ? rels.map(function (r) {
        return h("div", {"class": "card fcard drelrow", style: "--c:var(--model)"}, [
          h("span", {"class": "bar"}),
          h("span", {"class": "fname"}, r.f[0] + "[" + r.f[1] + "] → " + r.t[0] + "[" + r.t[1] + "]"),
          h("small", null, (r.fc === "many" ? "many" : "one") + " → " + (r.tc === "many" ? "many" : "one") +
                           (r.active ? "" : " · inactive"))
        ]);
      }) : h("p", {"class": "muted"}, "This table has no relationships."))
    ]);
    return;
  }
  var mm = (D.meta.models || []).filter(function (x) { return x.key === s.mkey; })[0];
  var r = mm && mm.diagram.rels[s.idx];
  if (!r) { mdPanelEmpty(); return; }
  var g = $("mdDiagram").querySelector('.drel[data-r="' + cssq(s.mkey + "|" + s.idx) + '"]');
  if (g) g.classList.add("sel");
  var sec = g && g.closest("section.dsec");
  if (sec) {
    [[r.f[0], r.f[1]], [r.t[0], r.t[1]]].forEach(function (pair) {
      var f = sec.querySelector('.dfield[data-t="' + cssq(pair[0]) + '"][data-c="' + cssq(pair[1]) + '"]');
      if (f) f.classList.add("keyhl");
    });
  }
  var card = function (value, ic, col, sub, tip) {
    return h("div", {"class": "rf-row one"}, h("div", {"class": "rf"},
      h("div", {"class": "card fcard", style: "--c:" + (col || "var(--page)"), title: tip || (sub ? sub + " · " + value : value)}, [
        h("span", {"class": "bar"}), icon(ic, 16), h("span", {"class": "fname"}, value), sub ? h("small", null, sub) : null
      ])));
  };
  var cardinality = (r.fc === "many" ? "Many" : "One") + " to " + (r.tc === "many" ? "many" : "one");
  var cardSymbols = "(" + (r.fc === "many" ? "*" : "1") + ":" + (r.tc === "many" ? "*" : "1") + ")";
  // Board M05 (2 Jan 2027): the two columns as cards, the cardinality and the filter direction as plain lines
  // under them, and for an inactive relationship a note on how DAX uses it and which one is active.
  var line = function (text) { return h("div", {"class": "rel-line"}, [h("span", {"class": "rel-tick", "aria-hidden": "true"}), text]); };
  var note = null;
  if (!r.active) {
    var on = (mm.diagram.rels || []).filter(function (x) {
      return x !== r && x.active && x.f[0] === r.f[0] && x.f[1] === r.f[1];
    })[0];
    note = h("div", {"class": "rel-note", role: "note"}, [icon("ui_info", 15),
      h("span", null, "Inactive: DAX uses it only through USERELATIONSHIP." +
        (on ? " " + on.f[0] + " \u2192 " + on.t[0] + " on the same column is the active one." : ""))]);
  }
  fill($("mdPanel"), [
    h("span", {"class": "badge k-model"}, "Relationship"),
    // the relationship icon in the text colour, as board M05 (2 Jan 2027)
    h("h2", null, [icon("relationship", 20, "is-emph"), r.f[0] + " → " + r.t[0],
                   r.active ? null : h("span", {"class": "tag bad"}, "Inactive")]),
    h("div", {"class": "relform"}, [
      card(r.f[1], "column", "var(--column)", r.f[0]),
      line(cardinality + " " + cardSymbols),
      card(r.t[1], "column", "var(--column)", r.t[0]),
      line((r.both ? "Both" : "Single") + " filter direction")
    ]),
    note
  ]);
}
var DTYPE_LABEL = {int64: "Int64", double: "Double", decimal: "Decimal", string: "String",
                   datetime: "DateTime", boolean: "Boolean", binary: "Binary", variant: "Variant"};
function dataTypeLabel(dt) {
  if (!dt) return "";
  return DTYPE_LABEL[String(dt).toLowerCase()] || (dt.charAt(0).toUpperCase() + dt.slice(1));
}
var FIELD_ID = {};
byId.forEach(function (n) {
  if (n.type === "column" || n.type === "measure")
    FIELD_ID[(n.mkey || "") + "\u241e" + (n.table || "") + "\u241e" + n.label] = n.id;
});
function fieldId(mkey, table, name) { return FIELD_ID[mkey + "\u241e" + table + "\u241e" + name] || ""; }
state.dZoom = 1;
function applyDiagramZoom() {
  var z = state.dZoom;
  zoomUi("md", z);
  $("mdDiagram").querySelectorAll(".dwrap").forEach(function (w) {
    var cv = w.querySelector(".dcanvas");
    cv.style.transform = "scale(" + z + ")";
    w.style.width = Math.round(+w.getAttribute("data-w") * z) + "px";
    w.style.height = Math.round(+w.getAttribute("data-h") * z) + "px";
  });
}
function setDiagramZoom(z) {
  state.dZoom = Math.max(0.3, Math.min(2, z));
  applyDiagramZoom();
}
$("mdZIn").addEventListener("click", function () { setDiagramZoom(state.dZoom * 1.25); });
$("mdZOut").addEventListener("click", function () { setDiagramZoom(state.dZoom / 1.25); });
$("mdZSlider").addEventListener("input", function () { setDiagramZoom(+this.value / 100); });
/* Fit: every model's diagram fits its card's width, at most 100%, centred; the card is as tall as what it holds.
   On phones (board VH23) the diagram opens at 40% or more so its tables can be read, and you drag to move round it. */
function fitDiagram() {
  var z = 1;
  var ws = Array.prototype.filter.call($("mdDiagram").querySelectorAll(".dwrap"), function (w) { return w.offsetParent; });
  if (!ws.length) return;
  ws.forEach(function (w) {
    var pan = w.parentNode, cs = getComputedStyle(pan);
    var room = pan.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    z = Math.min(z, room / +w.getAttribute("data-w"));
  });
  if (window.matchMedia && window.matchMedia("(max-width: 600px)").matches) z = Math.max(z, 0.4);
  setDiagramZoom(Math.min(z, 1));
  ws.forEach(function (w) { w.parentNode.scrollTo(0, 0); });
}
$("mdZFit").addEventListener("click", fitDiagram);
function cssq(v) { return (window.CSS && CSS.escape) ? CSS.escape(v) : String(v).replace(/"/g, '\\"'); }
function setModelMode(mode) {
  state.mdMode = mode;
  $("mdList").classList.toggle("on", mode === "list");
  $("mdDiag").classList.toggle("on", mode === "diagram");
  $("mdList").setAttribute("aria-pressed", String(mode === "list"));
  $("mdDiag").setAttribute("aria-pressed", String(mode === "diagram"));
  $("modelDoc").hidden = mode === "diagram";
  $("modelScroll").classList.toggle("dmode", mode === "diagram");
  $("mdDiagram").hidden = mode !== "diagram";
  $("mdZoom").hidden = mode !== "diagram";
  $("mdSide").hidden = mode !== "diagram";
  $("mdTypes").hidden = mode === "diagram" || openTab() !== "model";
  if (typeof syncFilters === "function") syncFilters();
  syncMdView();
  if (mode === "diagram") buildDiagram();
}
$("mdList").addEventListener("click", function () { setModelMode("list"); });
$("mdDiag").addEventListener("click", function () { setModelMode("diagram"); });
$("mdPanel").addEventListener("click", function (e) {
  var go = e.target.closest && e.target.closest("[data-go-id]");
  if (go) { e.stopPropagation(); go2(go.getAttribute("data-go-id")); return; }
  var det = e.target.closest && e.target.closest("[data-detail-c]");
  if (det) {
    e.stopPropagation();
    showColumnDetail(det.getAttribute("data-detail-m"), det.getAttribute("data-detail-t"), det.getAttribute("data-detail-c"));
  }
});
/* Jump to the Details list, open the column's row and show its DAX. */
function showColumnDetail(mkey, table, col) {
  setModelMode("list");
  var nid = fieldId(mkey, table, col);
  if (nid && revealModelRow(nid)) {
    var row = $("modelDoc").querySelector('.mrow[data-id="' + cssq(nid) + '"]');
    var pre = row && row.nextElementSibling;
    if (pre && pre.classList.contains("mcode")) {
      pre.hidden = false;
      var btn = row.querySelector(".mcodebtn");
      if (btn) btn.classList.add("on");
    }
  }
}
function go2(id) { go(id); }
/* A badge bar speaks for a run of relationships, so it lights all of them -
   hovering shows which lines it covers, clicking opens the table they meet at. */
function dRunLight(sec, id, on) {
  if (!sec || !id) return;
  sec.querySelectorAll('.drel[data-runs~="' + id + '"]').forEach(function (g) {
    g.classList.toggle("run", on);
  });
  sec.querySelectorAll('.dbar[data-run="' + id + '"]').forEach(function (g) {
    g.classList.toggle("run", on);
  });
}
$("mdDiagram").addEventListener("mouseover", function (e) {
  var bar = e.target.closest && e.target.closest(".dbar");
  if (!bar) return;
  dRunLight(bar.closest("section.dsec"), bar.getAttribute("data-run"), true);
});
$("mdDiagram").addEventListener("mouseout", function (e) {
  var bar = e.target.closest && e.target.closest(".dbar");
  if (!bar) return;
  dRunLight(bar.closest("section.dsec"), bar.getAttribute("data-run"), false);
});
$("mdDiagram").addEventListener("click", function (e) {
  var bar = e.target.closest && e.target.closest(".dbar");
  if (bar) {
    var sec = bar.closest("section.dsec");
    dRunLight(sec, bar.getAttribute("data-run"), false);
    state.mdSel = {kind: "table", mkey: sec.getAttribute("data-mkey"),
                   name: bar.getAttribute("data-t")};
    openMdSide();
    showDiagramSelection();
    return;
  }
  var rel = e.target.closest && e.target.closest(".drel");
  if (rel) {
    var parts = rel.getAttribute("data-r").split("|");
    state.mdSel = {kind: "rel", mkey: parts.slice(0, -1).join("|"), idx: +parts[parts.length - 1]};
    openMdSide();
    showDiagramSelection();
    return;
  }
  var card = e.target.closest && e.target.closest(".dcard");
  if (card) {
    state.mdSel = {kind: "table", mkey: card.getAttribute("data-m"), name: card.getAttribute("data-t")};
    openMdSide();
    showDiagramSelection();
    return;
  }
  state.mdSel = null;
  showDiagramSelection();
});
setModelMode("list");

/* Open a row's parents, scroll to it and flash it (used by "Show in Model"). */
function revealModelRow(id) {
  var row = null;
  $("modelDoc").querySelectorAll(".mrow[data-id]").forEach(function (r) { if (!row && r.getAttribute("data-id") === id) row = r; });
  if (!row) return false;
  var sec = row.closest("section.mdl"), rows = Array.prototype.slice.call(sec.querySelectorAll(".mrow"));
  sec.classList.remove("collapsed");
  for (var p = +row.getAttribute("data-p"); p >= 0; p = +rows[p].getAttribute("data-p")) rows[p].setAttribute("data-open", "1");
  if (row.hasAttribute("data-open")) row.setAttribute("data-open", "1");
  applyModelView();
  $("modelDoc").querySelectorAll(".mrow.sel").forEach(function (x) { x.classList.remove("sel"); });
  row.classList.add("sel");                       // stays marked until something else is opened
  row.scrollIntoView({block: "center"});
  flashRow(row);
  return true;
}

