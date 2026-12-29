# SPDX-License-Identifier: Apache-2.0
"""On phones the lineage page uses the design system's phone forms: a Sort by icon with a dot, header
counts with muted icons, an icon-only Export, Cleanup that reads Leave marked and Keep marked, and a
Visuals search that folds into an icon."""

from __future__ import annotations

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
    assert "tb-sort__btn" in page and "tb-sort__label" in page
    js = _js("09-model.js")
    assert 'classList.toggle("tb-sort__btn--active", !!state.mdSort || dir === "asc")' in js
    assert '"tb-sort__value"' in js


def test_headers_have_a_phone_summary_and_an_icon_export():
    assert "function summaryCounts" in _js("09-model.js")
    assert "summaryCounts([[V.tables.length" in _js("10-diagram.js")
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


def test_icons_help_is_behind_an_info_icon_and_display_options_is_a_map_menu():
    page = (WEB / "page.html").read_text(encoding="utf-8")
    assert 'class="tb-hint" id="appearHint"' in page and 'id="appearHintText" hidden' in page
    assert "appear-note" not in page
    assert 'class="gset tb-mapmenu" id="gSet"' in page
    assert "function appearHint" in _js("01-header.js")
    css = (WEB / "lineage.css").read_text(encoding="utf-8")
    assert "#gwrap .gset.tb-mapmenu{ left: 8px; right: 8px; width: auto; max-width: none }" in css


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
    assert (
        ".hrule > summary{ flex-wrap: nowrap; align-items: center; gap: 10px; padding: 10px 12px 10px 10px }"
        in css
    )
    assert '"class": "hname-w"' in _js("17-health.js")


def test_a_collapsed_report_folds_on_phones_too():
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    flex = css.index("#reportDoc .row1, #reportDoc .rep.fcollapsed .row1{ display: flex;")
    assert css.index("#reportDoc .rep.collapsed .row1{ display: none }") > flex


def test_phone_popups_open_full_width_and_tiles_keep_one_row():
    js = _js("05-controls.js")
    assert "function phonePop" in js and "if (phonePop(pop)) return;" in js
    assert 'set("width", (right - left) + "px")' in js
    assert "fitPop(menu)" in _js("21-phone.js")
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


def test_view_options_is_the_eye_alone_on_phones():
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    assert (
        ":is(#viewBtn, #rpViewBtn, #mdViewBtn, #hvViewBtn, #scopeBtn, #cleanBtn) > :is(.vlabel, .chev){ display: none }"
        in css
    )
    assert 'setAttribute("aria-label", "View options")' in _js("05-controls.js")


def test_descriptions_note_sits_behind_an_info_icon():
    js = _js("17-health.js")
    assert '"tb-sechead hcat-head"' in js and '"tb-hint__text hcat-note"' in js
    assert 'h("p", {"class": "muted pnote"}, catNotes[cat])' not in js


def test_scope_and_cleanup_are_icons_on_phones_with_their_own_icons():
    assert 'icon("ui_cleanup", 15), h("span", {"class": "vlabel"}, "Cleanup")' in _js("12-cleanup.js")
    assert 'icon("filter"' not in _js("12-cleanup.js")
    assert '$("scopeBtn").setAttribute("aria-label", "Scope: " + scopeShort())' in _js("19-workspace.js")
    flt = _js("14-filter.js")
    assert 'icon("filter"' not in flt and flt.count('icon("ui_filefilter"') == 3


def test_appearance_close_sits_at_the_top_right_everywhere():
    css = (WEB / "shell.css").read_text(encoding="utf-8")
    assert ".rail-foot .tb-btn{" not in css
    assert "tb-popover__close appear-x" in (WEB / "page.html").read_text(encoding="utf-8")
    pages = (WEB.parent / "pages.py").read_text(encoding="utf-8")
    assert "tb-popover__close appear-x" in pages and "appear-hint-in" in pages


def test_design_check_fixes():
    page = (WEB / "page.html").read_text(encoding="utf-8")
    for label in ("List view", "Clear marks", "Save filters", "Close cleanup view"):
        assert f">{label}</button>" in page
    assert '"sum-tbl tb-table--stack"' in _js("18-summary.js") and '"data-label": head[i - 1]' in _js(
        "18-summary.js"
    )
    assert 'matchMedia("(max-width: 600px)").matches)) setSide(true, false)' in _js("05-controls.js")
    views = (WEB / "views.css").read_text(encoding="utf-8")
    assert ".hscore:has(> .hscore-hint){ padding-right: calc(var(--tb-act-size) + 12px) }" in views
    assert "#aiDoc .hstat:not(.hscore) b{ font-size: 22px }" in views
    assert ".macts :is(button, a)::after" in views
    assert ".toolbar .tbtn.on .ic{ color: var(--tb-accent) }" in (WEB / "lineage.css").read_text(
        encoding="utf-8"
    )
    assert "font-size:11.5px" not in (WEB / "styles.css").read_text(encoding="utf-8")
