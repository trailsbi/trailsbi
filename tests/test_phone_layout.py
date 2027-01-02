# SPDX-License-Identifier: Apache-2.0
"""On phones the lineage page uses the design system's phone forms: a Sort by icon with a dot, header
counts with muted icons, an icon-only Export, Cleanup that reads Leave marked and Keep marked, and a
Visuals search that folds into an icon."""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "src" / "trailsbi" / "web"


def _js(name: str) -> str:
    return (WEB / "js" / name).read_text(encoding="utf-8")


def test_cleanup_reads_leave_marked_and_keep_marked():
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert ">Leave marked</span>" in page and ">Keep marked</span>" in page
    assert "Leave out marked</span>" not in page and "Keep only marked</span>" not in page
    assert '"Keep" : "Leave"' in _js("12-cleanup.js")


def test_sort_by_gets_a_dot_when_not_model_order():
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert "tb-sort__btn" in page and "tb-sort__label" not in page  # no "Sort by" label (view headers, 1 Jan)
    js = _js("09-model.js")
    assert 'classList.toggle("tb-sort__btn--active", !!state.mdSort || dir === "asc")' in js
    assert '"tb-sort__value"' in js


def test_headers_have_a_phone_summary_and_an_icon_export():
    assert "function summaryCounts" in _js("09-model.js")
    # The diagram card's counts are words, under the name on phones (boards VH22 and VH23, 1 Jan 2027).
    assert '"muted dname__n"' in _js("10-diagram.js")
    exp = _js("11-diagram-export.js")
    assert "tb-btn--phone-icon" in exp and '"aria-label": "Export"' in exp and '"tb-btn__label"' in exp


def test_visuals_search_folds_into_an_icon_and_wells_stack():
    rep = _js("08-reports.js")
    assert "tb-sectionhead__searchbtn" in rep and "tb-wells__label" in rep and "tb-wells__fields" in rep
    assert "tb-sectionhead--search-open" in _js("21-phone.js")
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    assert ".vfields .roleline{ grid-template-columns: minmax(0, 1fr)" in css
    assert ".cbar{ position: static }" in css


def test_menus_stay_inside_a_pane_that_clips_them():
    js = _js("05-controls.js")
    assert "function popBounds" in js and "overflowX" in js
    assert "room = popBounds(pop)" in js


def test_pages_and_filters_fold_on_phones():
    rep = _js("08-reports.js")
    assert '"class": "pbtn"' in rep and "function applyPagesPane" in rep and '"pcollapsed"' in rep
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    assert "#reportDoc .rep.pcollapsed .pgroup > :not(h5)" in css
    assert "#reportDoc .rep.fcollapsed .rfilters > :not(.fhead){ display: none }" in css
    assert ".rep.fcollapsed .rfilters .fsec{ display: block }" not in css


def test_severities_have_icons_and_go_icons_only_on_phones():
    from trailsbi.icons import ICONS

    for name in ("sev_error", "sev_warning", "sev_info", "sev_pass"):
        assert name in ICONS
    js = _js("17-health.js")
    assert "function sevBadge" in js and "function sevCounts" in js
    assert js.count('"tb-sev__word"') >= 4 and '"tb-kpi__label"' in js
    ds = (WEB / "ds" / "trailsbi.css").read_text(encoding="utf-8")
    assert ".tb-sev__word" in ds


def test_one_severity_palette_and_no_colour_blocks():
    js = _js("17-health.js")
    assert 'c: "var(--tb-danger)"' in js and 'c: "var(--tb-warning)"' in js and 'c: "var(--tb-info)"' in js
    assert "#b7791f" not in js and 'c: "var(--table)"' not in js
    assert '"hfind sev-" + HSEV' in js
    css = (WEB / "views.css").read_text(encoding="utf-8")
    assert '.hstat[data-k="info"] b{ color: var(--tb-info) }' in css
    assert "background: transparent !important }   /* the icon alone" in css
    ds = (WEB / "ds" / "trailsbi.css").read_text(encoding="utf-8")
    assert "--tb-danger: #B91C1C" in ds and "--tb-warning: #C2410C" in ds and "--tb-info: #1D4ED8" in ds


def test_workspace_cards_are_lineage_cards():
    ws = _js("19-workspace.js")
    assert (
        "var WS_W = 200, WS_HEAD = 54, WS_FOOT = 28, WS_H = 82, WS_GAP = 14, WS_COL = 60, WS_TOP = 50, WS_PAD = 24"
        in ws
    )
    assert "WS_HEAD = compact ? 34 : 54;" in ws
    lin = _js("02-graph-state.js")
    assert (
        "NODE_W = 200, NODE_TOP = 54, NODE_FOOT = 28" in lin and "COL_GAP = 60" in lin and "PAD = 24" in lin
    )
    assert '"class": "colhead", x: colX(ci), y: WS_TOP - 13' in ws and "ws-colhead" not in ws
    assert 'iconG("sev_error", {"class": "fic"' in ws and "it.counts || []" in ws


def test_the_graph_has_an_arrows_box_and_no_settings():
    # The Icons help went with the Appearance menu: Settings > Appearance says it under its title (30 Dec).
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert 'id="appearHint"' not in page and "appear-note" not in page
    assert "Mono makes every icon gray." in page
    # The Graph boards (1 Jan 2027): an Arrows box where the gear was, no display sliders.
    assert '<button id="gArrows" aria-pressed="false" title="Arrows: off" aria-label="Arrows">' in page
    assert page.index('id="arrowSeg"') < page.index('id="zIn"')
    assert 'id="gSet"' not in page and 'id="gSetBtn"' not in page
    js = (WEB / "js" / "16-graph-view.js").read_text(encoding="utf-8")
    assert "var GS = {textFade: 0, nodeSize: 1, linkWidth: 1, arrows: 0};" in js and 'type: "range"' not in js


def test_list_view_has_the_mode_switch_and_chevrons_and_no_count():
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert 'id="cleanPopCount"' not in page
    assert page.index('id="cleanFind"') < page.index('id="cleanPopEx"') < page.index('id="cleanTree"')
    js = _js("12-cleanup.js")
    assert "function treeToggle" in js and '"ct-tw tb-tree__toggle"' in js
    assert "▾" not in js and "▸" not in js
    assert (
        '$("cleanPopIn").setAttribute("aria-pressed"' in js
        and 'closest("#cleanPopIn")) { cleanInvertTo("include")' in js
    )


def test_phones_drop_the_passed_tile_and_keep_rule_rows_on_one_line():
    css = (WEB / "views.css").read_text(encoding="utf-8")
    assert '#healthDoc .hstat[data-k="pass"], #aiDoc .hstat[data-k="pass"]{ display: none }' in css
    assert "#aiDoc .hscore{ grid-column: 1 / -1;" in css
    # Rule rows are the design system's rule row part (board P05): its phone rule keeps one line of controls.
    ds = (WEB / "ds" / "trailsbi.css").read_text(encoding="utf-8")
    assert ".tb-rule__head{ flex-wrap: nowrap; align-items: center; gap: 10px; padding: 10px }" in ds
    assert '"class": "tb-rule__label"' in _js("17-health.js")


def test_a_collapsed_report_folds_on_phones_too():
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    flex = css.index("#reportDoc .row1, #reportDoc .rep.fcollapsed .row1{ display: flex;")
    assert css.index("#reportDoc .rep.collapsed .row1{ display: none }") > flex


def test_phone_popups_open_full_width_and_tiles_keep_one_row():
    js = _js("05-controls.js")
    assert "function phonePop" in js and "if (phonePop(pop)) return;" in js
    assert 'set("width", (right - left) + "px")' in js
    assert "phoneTypeFilter" not in _js("21-phone.js")  # kinds are in the Filters line now, not a phone menu
    views = (WEB / "views.css").read_text(encoding="utf-8")
    assert "#modelDoc .rep.mdl{ border: 0;" in views
    assert (
        "#healthDoc .hstat:not(.hscore) .tb-kpi__label, #aiDoc .hstat:not(.hscore) .tb-kpi__label{ order: -1 }"
        in views
    )
    shell = (WEB / "shell.css").read_text(encoding="utf-8")
    assert "#reportDoc .rep.fcollapsed .row1{ min-height: 0; padding-bottom: 0;" in shell


def test_by_item_rows_fit_on_phones():
    js = _js("17-health.js")
    assert '"class": "muted hmeta"' in js
    css = (WEB / "views.css").read_text(encoding="utf-8")
    assert ".hrule.htable > summary .hmeta{ display: none }" in css
    assert ".hrule.htable > summary{ flex-wrap: wrap; row-gap: 8px }" in css


def test_filtered_builds_get_a_compact_app_bar_button_on_phones():
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert 'class="filter-chip tb-filterchip"' in page
    js = _js("14-filter.js")
    assert '"tb-btn tb-btn--icon tb-appbar__filter"' in js and '"tb-appbar__filtercount"' in js
    assert 'insertBefore(top, $("qOpen"))' in js
    ds = (WEB / "ds" / "trailsbi.css").read_text(encoding="utf-8")
    assert ".tb-toolbar .tb-filterchip{ display: none }" in ds


def test_readiness_help_sits_behind_an_info_icon():
    js = _js("17-health.js")
    assert '"tb-hint tb-kpi__hint hscore-hint"' in js and 'id: "aiScoreHint", hidden: !state.aiHint' in js
    assert 'out.push(h("p", {"class": "muted pnote"}, catNotes[""]))' not in js


def test_view_options_is_a_square_eye_button_that_opens_the_views_settings():
    # 31 Dec: the toolbar's View options is a square default button with the eye alone, at every width, and
    # opens the view's own Settings page. The gear stays only on the sidebar's Settings item.
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert 'class="tb-btn viewopts" id="setBtn"' in page
    assert 'data-icon="ui_eye" data-size="16"></span></button>' in page and ">View options</span>" not in page
    assert "setgear" not in page and page.count('data-icon="ui_gear"') == 2
    assert '$("setBtn").title = setTip;' in _js("01-header.js")
    js = _js("22-settings.js")
    assert (
        'var SET_FOR_VIEW = {graph: "lineage", model: "model", report: "reports", health: "rows", ai: "rows"};'
        in js
    )
    assert '$("setBtn").hidden = !(onGraph || onModel || onRules || (onRep && D.pages.length));' in _js(
        "01-header.js"
    )
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    assert ":is(#scopeBtn, #cleanBtn) > :is(.vlabel, .chev){ display: none }" in css
    assert "function viewButtonKids" not in _js("05-controls.js")


def test_descriptions_note_sits_behind_an_info_icon():
    js = _js("17-health.js")
    assert '"tb-sechead hcat-head"' in js and '"tb-hint__text hcat-note"' in js
    assert 'h("p", {"class": "muted pnote"}, catNotes[cat])' not in js


def test_scope_and_cleanup_are_icons_on_phones_with_their_own_icons():
    assert 'icon("ui_cleanup", 15), h("span", {"class": "vlabel"}, "Cleanup")' in _js("12-cleanup.js")
    assert 'icon("filter"' not in _js("12-cleanup.js")
    ws = _js("19-workspace.js")
    # the model and report icons with their counts, not words, so the sidebar keeps one width
    assert 'h("span", {"class": "scope-n"}, [icon("ws_model", 14, "k-model"), String(nm)])' in ws
    assert 'h("span", {"class": "scope-n"}, [icon("nav_report", 14, "k-report"), String(nr)])' in ws
    assert '"Scope: " + (all ? "all, " : "") + words' in ws
    flt = _js("14-filter.js")
    assert 'icon("filter"' not in flt and flt.count('icon("ui_filefilter"') == 3


def test_appearance_close_sits_at_the_top_right_everywhere():
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    assert ".rail-foot .tb-btn{" not in css
    pages = (WEB.parent / "pages.py").read_text(encoding="utf-8")  # Scan and Diff keep their Appearance menu
    assert "tb-popover__close appear-x" in pages and "appear-hint-in" in pages


def test_design_check_fixes():
    page = (WEB / "page.html").read_text(encoding="utf-8")
    for label in ("List view", "Clear marks", "Save filters", "Close cleanup view"):
        assert f'<span class="cb-l">{label}</span></button>' in page
    assert '"sum-tbl tb-table--stack"' in _js("18-summary.js") and '"data-label": head[i - 1]' in _js(
        "18-summary.js"
    )
    assert 'matchMedia("(max-width: 600px)").matches)) setSide(true, false)' in _js("05-controls.js")
    views = (WEB / "views.css").read_text(encoding="utf-8")
    assert ".hscore:has(> .hscore-hint){ padding-right: calc(var(--tb-act-size) + 12px) }" in views
    assert "#aiDoc .hstat:not(.hscore) b{ font-size: 22px }" in views
    assert ".macts :is(button, a)::after" in views
    assert ".toolbar .tbtn.on .ic{ color: var(--tb-text-emphasis) }" in (WEB / "lineage.css").read_text(
        encoding="utf-8"
    )
    assert "font-size:11.5px" not in (WEB / "styles.css").read_text(encoding="utf-8")


def test_model_diagram_card_fills_the_view_and_fits_on_first_show():
    diagram = _js("10-diagram.js")
    assert 'h("div", {"class": "dbody"}, h("div", {"class": "dpan"}' in diagram
    assert "body.appendChild(zoom)" in diagram and "requestAnimationFrame(fitDiagram)" in diagram
    assert '$("modelScroll").classList.toggle("dmode", mode === "diagram")' in _js("11-diagram-export.js")
    views = (WEB / "views.css").read_text(encoding="utf-8")
    assert "#mdDiagram > .dsec{ flex: none;" in views and "#mdDiagram .dbody > .maptools{" in views


def test_model_diagram_has_the_maps_vertical_toolbar_and_a_phone_hint():
    """Boards M03 to M06, VH22 and VH23 (1 Jan 2027): the zoom is the maps' toolbar, without Compact and Detailed."""
    page = (WEB / "page.html").read_text(encoding="utf-8")
    tools = page[page.index('id="mdZoom"') :]
    tools = tools[: tools.index("</div>\n  </div>")]
    assert 'class="maptools no-density"' in page and "seg-v" not in tools and 'id="mdZLevel"' not in page
    at = [tools.index(k) for k in ('id="mdZIn"', 'id="mdZSlider"', 'id="mdZOut"', 'id="mdZFit"')]
    assert at == sorted(at)
    exp = _js("11-diagram-export.js")
    assert 'zoomUi("md", z)' in exp and "Math.max(z, 0.4)" in exp
    diagram = _js("10-diagram.js")
    assert '"class": "dfold"' in diagram and "Drag to move around the diagram." in diagram
    views = (WEB / "views.css").read_text(encoding="utf-8")
    assert ".dsec.folded > .dbody{ display: none }" in views and "#mdSide.collapsed{ display: none }" in views


def test_view_header_and_change_since_last_run(tmp_path):
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert (
        '<div class="tb-viewhead vh-row" id="viewHead"><button class="setback" id="setBack" type="button" hidden>'
        in page
    )
    assert '<h2 id="viewTitle" class="tb-viewhead__title">' in page
    header = _js("01-header.js")
    assert 'health: "Rule checks on the model, to fix before you publish."' in header
    assert 'lastRunChange(area, x[1], n, x[0] === 1 ? "" : "problem")' in _js("17-health.js")
    assert "lastRunChange" not in _js("18-summary.js")  # only Health and AI readiness say it (30 Dec)

    from trailsbi import last_run

    doc = {
        "rules": [
            {"id": "A", "area": "health", "severity": "error", "checked": True},
            {"id": "B", "area": "health", "severity": "info", "checked": True},
            {"id": "C", "area": "ai", "severity": "warning", "checked": True},
        ],
        "findings": [
            {"rule": "A", "area": "health"},
            {"rule": "A", "area": "health"},
            {"rule": "C", "area": "ai"},
        ],
        "readiness": {"score": 50},
        "objects": [
            {"kind": "table"},
            {"kind": "measure"},
            {"kind": "column", "expressions": [{"language": "DAX"}]},
        ],
        "items": [{"kind": "semanticModel"}],
    }
    got = last_run.counts(doc)
    assert got["health"] == {"error": 2, "warning": 0, "info": 0, "pass": 1}
    assert got["ai"] == {"error": 0, "warning": 1, "info": 0, "pass": 0, "score": 50}
    assert "summary" not in got
    assert last_run.compare(None, None, doc) is None


def test_settings_holds_appearance_and_every_view_option():
    # The Settings boards (ST01 to ST11, 30 Dec): an overview, then Appearance, Row actions and the Lineage, Model
    # and Reports pages, each option a switch with its own line. Changes apply at once and are saved in this
    # browser under one key, with today's defaults.
    page = (WEB / "page.html").read_text(encoding="utf-8")
    sets = page[page.index('<section class="tab" id="tab-set">') :]
    assert re.findall(r'data-page="(\w+)"', sets) == [
        "overview",
        "appearance",
        "rows",
        "lineage",
        "model",
        "reports",
    ]
    for id_, on in (("optAuto", True), ("optUnused", False), ("optHidden", False), ("optHome", False),
                    ("mdShowAuto", False), ("mdShowRel", False), ("mdShowRoles", False),
                    ("mdHoverActions", True), ("rpOther", True)):  # fmt: skip
        assert f'role="switch" class="setsw" id="{id_}"' + (" checked" if on else "") + ">" in sets, id_
    assert "Settings are saved in this browser and apply as soon as you change them." in sets
    assert "Save" not in re.sub(r"<[^>]+>", " ", sets).replace("saved", "")
    state = _js("02-graph-state.js")
    assert 'var SETTINGS_KEY = "trailsbi.settings";' in state
    assert 'hideAuto: savedSetting("hideAuto", true)' in state
    assert 'state.mdHoverActions = savedSetting("rowHover", true);' in _js("09-model.js")
    assert 'state.rpOther = savedSetting("rpOther", true);' in _js("08-reports.js")
    js = _js("22-settings.js")
    assert "saveSetting(SET_SAVE[id], e.target.checked)" in js
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    assert (
        ".rail.setting > .tb-nav:not(.tb-setnav), .rail.setting > .tb-sidebar__spacer{ display: none }" in css
    )


def test_view_headers_put_every_action_in_the_title_row():
    """The design system's View headers (approved 1 Jan 2027, boards VH01 to VH17)."""
    page = (WEB / "page.html").read_text(encoding="utf-8")
    head = page[page.index('id="viewHead"') : page.index('id="filterLine"')]
    order = ["viewTitle", "viewInfo", "viewDesc", "toolbar", "setBtn", "fltBtn", "cleanBtn", "lnModeSeg"]
    at = [head.index(f'id="{k}"') for k in order]
    assert at == sorted(at)
    assert 'id="mdModeSeg"' in head and ">List</span>" in head and 'id="sumActs"' in head
    line = page[page.index('id="filterLine"') :]
    assert (
        line.index('id="types"')
        < line.index('id="mdTypes"')
        < line.index('id="wsTypes"')
        < line.index("</section>")
    )
    # Scope is page-wide, at the top of the sidebar, and the nav item stays Workspace (1 Jan).
    side = page[page.index('class="tb-sidebar') :]
    assert (
        side.index('id="scopeBox"') < side.index('data-tab="graph"')
        and ">Workspace</button>" in side
        and "Workspace(s)" not in page
    )
    # Compact and Detailed live in the map's own vertical toolbar, with the zoom slider.
    for pre in ("", "ws"):
        tools = page[page.index(f'id="{pre}MapTools"' if pre else 'id="mapTools"') :]
        assert (f'id="{pre or "z"}ZSlider"' if pre else 'id="zSlider"') in tools[:3000] and "seg-v" in tools[
            :3000
        ]
    js = _js("23-viewhead.js")
    assert (
        "function syncFilters" in js
        and '"trailsbi.filterLine"' in js
        and 'classList.toggle("desc-open"' in js
    )
    summary = _js("18-summary.js")
    assert '"tb-split sum-split"' in summary and "Anonymized summary" in summary
    shell = (WEB / "shell.css").read_text(encoding="utf-8")
    assert ".maptools{ position: absolute; top: 0; bottom: 0; right: 12px;" in shell
    # The toolbar rests see-through and ends with Dock on every canvas (2 Jan 2027).
    assert "opacity: .3; transition: opacity .15s" in shell
    assert (
        ".maptools:hover, .maptools:focus-within, .maptools.awake, .maptools.dock-open{ opacity: 1 }" in shell
    )
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert page.count('class="mt-dock"') == 3
    for pop in ("mapDockPop", "wsDockPop", "mdDockPop"):
        assert f'aria-controls="{pop}"' in page and f'id="{pop}"' in page
    # Local and its steps sit in the Graph toolbar, between Arrows and the zoom controls, not in the title row.
    tools = page[page.index('id="mapTools"') : page.index('id="wsMapTools"')]
    assert tools.index('id="gArrows"') < tools.index('id="gLocal"') < tools.index('id="zIn"')
    assert 'class="glocal"' not in page
    assert "#mdDiagram .dbody{ min-height: 300px;" in (WEB / "views.css").read_text(encoding="utf-8")
    assert ".fline .types{" in (WEB / "lineage.css").read_text(encoding="utf-8")


def test_cleanup_buttons_are_square_icons_on_phones():
    """Reports Cleanup on phones (design system, 1 Jan 2027): List view, Clear marks, Save filters and Close are
    icon-only square buttons, named in their label and tooltip; laptops show the icons before the words."""
    page = (WEB / "page.html").read_text(encoding="utf-8")
    for bid, name in (
        ("cleanList", "List view"),
        ("cleanClear", "Clear marks"),
        ("cleanSave", "Save filters"),
        ("cleanDone", "Close cleanup view"),
    ):
        tag = page[page.index(f'id="{bid}"') :]
        tag = tag[: tag.index("</button>")]
        assert f'aria-label="{name}" title="{name}"' in tag and f'<span class="cb-l">{name}</span>' in tag
    shell = (WEB / "shell.css").read_text(encoding="utf-8")
    assert (
        ".cbar .tbtn.cb-act > .seg-ic{ display: inline-flex }" in shell
        and ".cbar .cb-act > .cb-l{ display: none }" in shell
    )
    assert ".cbar .cb-act > .seg-ic{ display: none }" not in shell
