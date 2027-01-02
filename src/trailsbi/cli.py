# SPDX-License-Identifier: Apache-2.0
"""Command line entry point: ``trailsbi [PROJECT] [-o OUTPUT] [--open] [--embed]``."""

from __future__ import annotations

import argparse
import datetime as _dt
import re
import sys
import webbrowser
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path

from . import last_run
from .ai_readiness import ai_readiness
from .brand import PARTNER_LINE, PRODUCT, VERSION
from .diff_command import DiffError, diff_command
from .embed import EmbedError, adopt, embed
from .filterfile import FilterError, FilterSpec, apply_filter, read_filter
from .graph import build_graph, downstream_counts
from .health import health
from .history import HistoryError, check_name
from .model import Model, load_model_dir, model_diagram
from .outputs import OutputError
from .project import Project, ProjectError, Workspace, expand, resolve
from .record import Recorder
from .render import page_data, render_html
from .report import load_report_dir
from .report_page import PageError, add_page
from .report_page import check as check_page
from .runs_command import runs_command
from .scan_command import scan_command
from .snapshot import Selection
from .utils import UNREAD, WARNINGS, warn, warn_unread
from .workspace import SelectionError, build_items, default_scope, labels, list_lines, sel_names, select

_COUNT_WORDS = {
    "model": ("semantic model", "semantic models"),
    "report": ("report", "reports"),
    "source": ("data source", "data sources"),
    "query": ("query/parameter", "queries/parameters"),
    "table": ("table", "tables"),
    "column": ("column", "columns"),
    "measure": ("measure", "measures"),
    "visual": ("visual", "visuals"),
    "page": ("page", "pages"),
}
_SEVERITY_WORDS = {3: ("error", "errors"), 2: ("warning", "warnings"), 1: ("info", "info")}


def _plural(n: int, words: tuple) -> str:
    return f"{n} {words[0] if n == 1 else words[1]}"


SUITE_HELP = """TrailsBI: free tools that read a Power BI project (PBIP) on your machine.

  lineage   TrailsBI Lineage: one page with the lineage, model, reports, health
            and AI readiness of a project
  scan      TrailsBI Scan: passwords, keys and typed data in a project's files
  diff      TrailsBI Diff: what changed between two versions, and what breaks
  runs      the runs saved on this machine
  mcp       for AI agents: an MCP server for Claude Code, Copilot and others

"trailsbi PATH" is short for "trailsbi lineage PATH", whose options follow.
Each command has its own --help. A folder named like a command is reached as
"trailsbi ./lineage"."""

LINEAGE_HELP = """TrailsBI Lineage: follow any field from source to visual. Builds one offline
HTML page with the lineage, model, reports, health and AI readiness of a Power BI
project. "trailsbi PATH" does the same."""


def build_parser(prog: str = "trailsbi") -> argparse.ArgumentParser:
    """The command line options of TrailsBI Lineage, as "trailsbi" or "trailsbi lineage"."""
    ap = argparse.ArgumentParser(
        prog=prog,
        description=SUITE_HELP if prog == "trailsbi" else LINEAGE_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--version", action="version", version=f"{PRODUCT} {VERSION}")
    ap.add_argument(
        "project",
        nargs="*",
        default=["."],
        help="a .pbip file, the folder that holds it, a .Report folder, or a folder with several "
        "projects for a workspace page; give several folders to read workspaces together, such as "
        "one with reports and one with the semantic models they use (default: the current folder)",
    )
    ap.add_argument(
        "-o",
        "--output",
        help="where to write the HTML page; a file name is also the name the page shows (default: "
        '"TrailsBI Lineage - <project> - <date time>.html" in the current folder, named after the '
        "semantic model when you build just one)",
    )
    ap.add_argument("--open", action="store_true", help="open the page in your browser")
    ap.add_argument(
        "--embed",
        action="store_true",
        help="show the report inside Power BI: write its data into the project's semantic model as "
        "a hidden TrailsBI table, and add a hidden TrailsBI page to the report with the TrailsBI "
        "visual on it. Close the project in Power BI Desktop first. The HTML page is then written "
        "only when -o or --open is given.",
    )
    ap.add_argument(
        "--run",
        metavar="NAME",
        help="name this run, to find it again: every run is saved on this machine, and named ones are "
        'kept until you delete them ("trailsbi runs" lists them)',
    )
    ap.add_argument("--no-save", action="store_true", help="don't save this run")
    sel = ap.add_argument_group(
        "choosing what to build in a workspace folder",
        "Without these the whole folder is built. A name may be the display name, the path inside "
        "the folder or the folder name, with or without the .SemanticModel / .Report suffix, and "
        "may use * wildcards. Repeat a flag or separate names with commas.",
    )
    sel.add_argument(
        "-w",
        "--workspace",
        action="append",
        metavar="NAME",
        help="build the reports and models of this workspace",
    )
    sel.add_argument("-m", "--model", action="append", metavar="NAME", help="build this semantic model")
    sel.add_argument("-r", "--report", action="append", metavar="NAME", help="build this report")
    sel.add_argument(
        "--with-reports", action="store_true", help="also build every report on the chosen semantic models"
    )
    sel.add_argument(
        "--filter",
        metavar="FILE",
        help='a JSON file with "scope" (which semantic models and reports to build, as the Scope menu '
        'saves it) and "filter" (reports, pages and visuals to include or exclude, as Cleanup saves it)',
    )
    sel.add_argument(
        "--list", action="store_true", help="list the semantic models and reports in the folder, then stop"
    )
    sel.add_argument(
        "--split",
        action="store_true",
        help="write one page per semantic model with the reports that use it, into the folder -o names",
    )
    return ap


def _load(target):
    """Reads the semantic models and reports of a project or workspace. Returns (models, reports)."""
    if isinstance(target, Project):
        model_dirs = [target.model_dir] if target.model_dir else []
        items = [(target.report_dir, target.model_dir, target.external_model)] if target.report_dir else []
    else:
        model_dirs, items = target.models, target.reports
    workspace = isinstance(target, Workspace)
    models, reports, key_of = [], [], {}
    for model_dir in model_dirs:
        label, rel = target.label(model_dir)
        print(f"  Semantic model: {rel}")
        model = Model()
        try:
            fmt = load_model_dir(model_dir, model)
        except Exception as exc:  # one broken model should not stop a whole workspace
            if not workspace:
                raise
            warn_unread(model_dir, f"Could not read the semantic model {rel}: {exc}")
            continue
        models.append(
            {
                "key": rel,
                "name": label,
                "rel": rel,
                "model": model,
                "format": fmt,
                "dir": model_dir,
                "space": target.space_of(model_dir) if workspace else "",
            }
        )
        key_of[model_dir] = rel
    for note in target.notes:
        warn(note)
    for report_dir, model_dir, published in items:
        external = published
        label, rel = target.label(report_dir)
        model_key = key_of.get(model_dir) if model_dir else None
        if model_dir and not model_key:  # its model was left out of the build (or could not be read)
            external = {
                "label": target.label(model_dir)[0],
                "workspace": target.space_of(model_dir) if workspace else "",
                "id": "",
            }
        uses = f" (uses {target.label(model_dir)[0]})" if workspace and model_key else ""
        if workspace and not model_key and external:
            uses = f" (live: {external.get('label')})"
        print(f"  Report:         {rel}{uses}")
        try:
            report = load_report_dir(report_dir)
        except Exception as exc:
            if not workspace:
                raise
            warn_unread(report_dir, f"Could not read the report {rel}: {exc}")
            continue
        if report:
            report.update(
                {
                    "key": rel,
                    "name": label,
                    "rel": rel,
                    "dir": report_dir,
                    "model": model_key,
                    "external": None if model_key else external,
                    "space": target.space_of(report_dir) if workspace else "",
                }
            )
            reports.append(report)
    return models, reports


def _summary(counts, graph, sections) -> str:
    lines = [
        "  " + ", ".join(_plural(counts[k], words) for k, words in _COUNT_WORDS.items()),
        f"  {len(graph.edges)} dependencies",
    ]
    tally = defaultdict(int)
    for rule in sections:
        tally[rule["severity"]] += len(rule["items"])
    failing = sum(1 for rule in sections if rule["items"])
    lines.append(
        f"  Health: {failing} of {len(sections)} rules have findings · "
        + ", ".join(_plural(tally[k], _SEVERITY_WORDS[k]) for k in (3, 2, 1))
    )
    missing = next((r for r in sections if r["id"] == "MISSING_FIELDS"), None)
    if missing and missing["items"]:
        lines.append(f"  Fields missing from the semantic model: {len(missing['items'])}")
    return "\n".join(lines)


def default_file_name(name: str, when: _dt.datetime) -> str:
    """'TrailsBI Lineage - <name> - <date time>.html'; the time uses no characters Windows refuses."""
    return f"TrailsBI Lineage - {name} - {when:%Y-%m-%d %H-%M}.html"


def _output_path(output, name: str, when: _dt.datetime) -> Path:
    """Where to write the page: the given file, or the default file name in the given folder."""
    default = default_file_name(name, when)
    if not output:
        return Path.cwd() / default
    out = Path(output).expanduser()
    return out / default if out.is_dir() else out


def run(
    project_path=".",
    output=None,
    open_page=False,
    embed_data=False,
    models=None,
    reports=None,
    filter_file=None,
    with_reports=False,
    list_only=False,
    workspaces=None,
    split=False,
    save=False,
    run_name=None,
) -> Path | None:
    """Builds the page for one project and returns where it was written.

    With `embed_data`, also writes the page data into the project's semantic model and adds the
    TrailsBI page and visual to the report (when the report can take them; otherwise says why).
    The HTML page itself is then written only when `output` or `open_page` asks for it.
    `filter_file` is a --filter file: its "scope" chooses like `models` and `reports`, and its
    "filter" leaves reports, pages and visuals out of the analysis.
    `save` keeps a snapshot in the saved runs, called `run_name` when that is given.
    """
    WARNINGS.clear()
    UNREAD.clear()
    started = _dt.datetime.now()
    try:
        spec = read_filter(filter_file) if filter_file else None
    except FilterError as exc:
        raise ProjectError(str(exc)) from exc
    scope = spec.scope if spec else None
    if run_name is not None:
        check_name(run_name)
    rec = Recorder(save, run_name)
    project = resolve(project_path)
    targets = project_path if isinstance(project_path, (list, tuple)) else [project_path]
    rec.start(project, list(targets) or ["."], _selection(models, reports, workspaces, with_reports, spec))
    workspace = isinstance(project, Workspace)
    chosen = False
    if workspace:
        project.names = labels(project.models, project.rel)
        project.names.update(labels([r for r, _m, _p in project.reports], project.rel))
        rlabels = {r: project.names[r] for r, _m, _p in project.reports}
        mlabels = {m: project.names[m] for m in project.models}
        if list_only:
            print(f"Workspace: {project.name}")
            print("\n".join(list_lines(project, mlabels, rlabels)))
            return None
        try:
            chosen = select(project, mlabels, rlabels, models, reports, with_reports, workspaces, scope)
        except SelectionError as exc:
            raise ProjectError(str(exc)) from exc
    elif list_only or models or reports:
        if list_only:
            print(f"{project.name} is one project:")
            if project.model_dir:
                print(f"  Semantic model: {project.label(project.model_dir)[0]}")
            if project.report_dir:
                print(f"  Report:         {project.label(project.report_dir)[0]}")
            return None
        warn("--model and --report choose within a workspace folder; this is one project.")
    if not workspace and scope and any(scope.values()):
        warn('The filter\'s "scope" chooses within a workspace folder; this is one project.')
    if split and not workspace:
        warn("--split makes one page per semantic model in a workspace folder; this is one project.")
        split = False
    if split and embed_data:
        raise ProjectError("--split and --embed do not go together: --embed works on one report at a time.")
    if workspace and embed_data:
        raise ProjectError(
            f"{project.name} holds {len(project.reports)} reports and "
            f"{len(project.models)} semantic models.\n"
            "--embed adds TrailsBI to one report at a time: run it on that report's .pbip file or folder."
        )
    no_page = None
    if embed_data:
        try:
            check_page(project.report_dir)  # before anything in the project changes
        except PageError as exc:
            no_page = str(exc)
        adopt(project.model_dir)  # an unmarked TrailsBI table from the preview: leave it out from now on
    if split:
        return _split(project, chosen, started, output, open_page, spec, rec)
    out = _build(
        project,
        workspace,
        chosen,
        started,
        output,
        open_page,
        embed_data,
        no_page,
        title=_page_name(project, chosen, output, embed_data),
        spec=spec,
        rec=rec,
    )
    rec.save()
    return out


def _selection(models, reports, workspaces, with_reports, spec) -> Selection:
    scope = spec.scope if spec else {"models": [], "reports": [], "workspaces": []}
    rules = None
    if spec and spec.mode:
        rules = {spec.mode: {"reports": spec.reports, "pages": spec.pages, "visuals": spec.visuals}}
    return Selection(
        models=sel_names(models) + scope["models"],
        reports=sel_names(reports) + scope["reports"],
        workspaces=sel_names(workspaces) + scope["workspaces"],
        with_reports=with_reports,
        filter=rules,
    )


def _page_name(project, chosen, output, embed_data) -> str | None:
    """The name the page shows, when it is not the project's or workspace's: the file name -o
    gives, else the semantic model when the selection is one model. With --embed the page keeps
    the project's name, so it shows the same data as the TrailsBI visual."""
    if output and not embed_data and not Path(output).expanduser().is_dir():
        return Path(output).expanduser().stem or None
    if chosen and len(project.models) == 1:
        return project.label(project.models[0])[0]
    return None


def _groups(ws: Workspace) -> list:
    """(name, model folders, report entries) for each page --split writes: a semantic model with
    the reports that use it, then the reports on each model the folders do not hold."""
    out = []
    for m in ws.models:
        out.append((ws.label(m)[0], [m], [r for r in ws.reports if r[1] == m]))
    published = defaultdict(list)
    for r in ws.reports:
        if r[1] is None:
            published[(r[2] or {}).get("label") or "Unknown semantic model"].append(r)
    for label, rs in sorted(published.items()):
        out.append((f"{label} (published)", [], rs))
    return out


def _check_filter(project: Workspace, spec) -> None:
    """Before --split filters each page apart: warns once for rules that match nothing in the
    whole run, and stops when an include filter keeps nothing."""
    reports = []
    for report_dir, _model, _published in project.reports:
        label, rel = project.label(report_dir)
        try:
            report = load_report_dir(report_dir)
        except Exception:  # _build says why when it reads it again
            continue
        if report:
            reports.append({**report, "key": rel, "name": label, "rel": rel})
    try:
        apply_filter(spec, reports)
    except FilterError as exc:
        raise ProjectError(str(exc)) from exc


def _split(project: Workspace, chosen, started, output, open_page, spec, rec) -> Path:
    """Writes one page per semantic model and its reports, into one folder; returns the folder."""
    if output and Path(output).suffix.lower() in (".html", ".htm"):
        raise ProjectError("With --split, -o is the folder to write the pages into, not an .html file.")
    folder = (
        Path(output).expanduser() if output else Path.cwd() / default_file_name(project.name, started)[:-5]
    )
    folder.mkdir(parents=True, exist_ok=True)
    groups = _groups(project)
    print(
        f"Splitting {project.name} into {len(groups)} pages, one per semantic model with its reports"
        + (" (as chosen)" if chosen else "")
    )
    for note in project.notes:
        warn(note)
    if spec and spec.mode:
        _check_filter(project, spec)
    used = set()
    for name, ms, rs in groups:
        dirs = ms + [r[0] for r in rs]
        spaces = [sp for sp in project.spaces if any(project.space_of(d) == sp[0] for d in dirs)]
        sub = replace(project, name=name, models=ms, reports=rs, notes=[], spaces=spaces)
        stem = _safe_name(name)
        n = 2
        while stem.lower() in used:
            stem = f"{_safe_name(name)} ({n})"
            n += 1
        used.add(stem.lower())
        print("\n" + "-" * 60)
        several = len(ms) + len(rs) > 2 or len(rs) > 1  # else an ordinary one-report page
        _build(
            sub,
            several,
            chosen,
            started,
            folder / f"{stem}.html",
            False,
            False,
            None,
            scope_all=True,
            spec=spec,
            part=True,
        )
    print(f"\nWrote {len(groups)} pages to {folder}")
    print(PARTNER_LINE)
    if rec.wanted:  # one run of everything, as without --split
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            WARNINGS.clear()
            rec.do(lambda: _analyse(project, True, spec, rec))
    rec.save()
    if open_page:
        webbrowser.open(folder.resolve().as_uri())
    return folder


def _print_filter(summary: dict) -> None:
    rules = _plural(len(summary["rules"]), ("rule", "rules"))
    how = "keeping only" if summary["mode"] == "include" else "leaving out"
    pages = [p for r in summary["out"] for p in r["pages"]]
    print(f"  Filter: {how} {rules} from {summary['file']}")
    print(
        "  Left out: "
        + ", ".join(
            [
                _plural(sum(r["whole"] for r in summary["out"]), _COUNT_WORDS["report"]),
                _plural(sum(p["whole"] for p in pages), _COUNT_WORDS["page"]),
                _plural(sum(len(p["visuals"]) for p in pages), _COUNT_WORDS["visual"]),
            ]
        )
    )


def _safe_name(name: str) -> str:
    """A page name as a file name Windows accepts."""
    return re.sub(r'[\\/:*?"<>|]+', "-", name).strip(" .-") or "page"


def _analyse(project, workspace, spec, rec, part=False) -> tuple:
    """Reads the chosen reports and models and works out everything the page and the snapshot show."""
    models, reports = _load(project)
    every_report = reports
    rec.identify(models, reports)
    summary = None
    if spec and spec.mode:
        try:
            reports, summary = apply_filter(spec, reports, quiet=part)
        except FilterError as exc:
            raise ProjectError(str(exc)) from exc
        if part:
            summary["part"] = True
        _print_filter(summary)

    graph, pages = build_graph(models, reports)
    downstream_counts(graph)
    sections = health(graph, models, reports)
    ai_rules = ai_readiness(graph, models, reports)
    found = list(WARNINGS)  # what taking the snapshot has to say isn't for the page
    rec.take(project, workspace, models, reports, every_report, graph, (sections, ai_rules))
    WARNINGS[:] = found
    return models, reports, summary, graph, pages, sections, ai_rules


def _build(
    project,
    workspace,
    chosen,
    started,
    output,
    open_page,
    embed_data,
    no_page,
    scope_all=False,
    title=None,
    spec=None,
    part=False,
    rec=None,
) -> Path | None:
    """Reads the chosen reports and models and writes the page (or, with embed_data, the table).

    `title` is the name the page shows and the default file name uses (the project's otherwise).
    `spec` is the --filter file; `part` says this page is one of the pages --split writes, which
    have been checked together (see _check_filter), so rules that match nothing here don't warn.
    """
    name = title or project.name
    WARNINGS.clear()
    if workspace:
        print(
            f"Scanning workspace: {project.name} "
            + (f"[{', '.join(sp[0] for sp in project.spaces)}] " if len(project.spaces) > 1 else "")
            + f"({len(project.reports)} reports, {len(project.models)} semantic models"
            + (", as chosen" if chosen else "")
            + ")"
        )
    else:
        print(f"Scanning: {project.name}")
    rec = rec or Recorder(None, False)
    models, reports, summary, graph, pages, sections, ai_rules = _analyse(project, workspace, spec, rec, part)

    counts = defaultdict(int)
    for node in graph.nodes.values():
        if not node.get("auto") and node.get("icon") != "allpages":  # report-level filters are not a page
            counts[node["type"]] += 1
    counts["model"] = len(models)
    counts["report"] = len(reports)
    meta = {
        "name": name,
        "workspace": workspace,
        "spaces": [sp[0] for sp in project.spaces] if workspace and len(project.spaces) > 1 else [],
        "generated": started.strftime("%Y-%m-%d %H:%M"),
        "modelFormat": ", ".join(sorted({m["format"] for m in models if m["format"]})) or "none",
        "reportFormat": ", ".join(sorted({r["format"] for r in reports})) or "none",
        "warnings": list(WARNINGS),
        "counts": counts,
        "models": [
            {
                "key": m["key"],
                "name": m["name"],
                "format": m.get("format"),
                "outline": getattr(m["model"], "outline", []),
                "live": getattr(m["model"], "live_ref", None),
                "liveId": m.get("live_src"),
                "diagram": model_diagram(getattr(m["model"], "bpa_inv", None)),
                "space": m.get("space") or "",
            }
            for m in models
        ],
        "reports": [
            {
                "key": r["key"],
                "name": r["name"],
                "model": r["model"],
                "external": (r["external"] or {}).get("label"),
                "space": r.get("space") or "",
            }
            for r in reports
        ],
    }
    if summary:
        meta["filter"] = summary
    if (
        rec.root and rec.fault is None
    ):  # saved runs: the tiles say how their counts changed since the last one
        last = last_run.compare(rec.root, rec.project, rec.doc)
        if last:
            meta["lastRun"] = last
    extra = None
    if workspace:
        meta["scope"] = default_scope(graph, models, reports, chosen or scope_all)
        items, item_edges = build_items(graph, models, reports)
        extra = {"items": items, "itemEdges": item_edges}

    blob = page_data(graph, pages, sections, meta, ai_rules, extra)
    print("\n" + _summary(counts, graph, sections))
    if workspace and not meta["scope"]["all"]:
        print("  The workspace is large, so the page opens on one semantic model. Use Scope to pick others.")

    if embed_data:
        path, n, new, table = embed(project.model_dir, blob)
        label, rel = project.label(project.model_dir)
        print(
            f"\n{'Added' if new else 'Updated'} the TrailsBI table in {rel} "
            f"({n} {'part' if n == 1 else 'parts'}, {len(blob):,} characters): {path.name}"
        )
        print(
            "  Open the project in Power BI Desktop and refresh the TrailsBI table (Home > Refresh).\n"
            "  It holds this report's names, DAX and data source addresses, and what someone typed into the\n"
            "  project, such as a password: anyone who can open the report can read it in the\n"
            "  TrailsBI visual. trailsbi scan looks for passwords."
        )
        if no_page:
            print(f"\nDid not add the TrailsBI page to the report: {no_page}")
        else:
            done = add_page(project.report_dir, table)
            _, rrel = project.label(project.report_dir)
            if done["page"] == "added":
                print(
                    f"Added the TrailsBI page (hidden in view mode) to {rrel}, "
                    f"with the TrailsBI visual {done['visual']}"
                )
            else:
                print(f"The TrailsBI page is already in {rrel}; left as it is")
                if done["visual_written"]:
                    print(f"  Updated the TrailsBI visual in the report to {done['visual']}")
        if not (output or open_page):
            return None

    out = _output_path(output, name, started)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(graph, pages, sections, meta, ai_rules, blob), encoding="utf-8")
    print(f"\nWrote {out}")
    if not part:  # a --split run says it once, after all its pages
        print(PARTNER_LINE)
    if open_page:
        webbrowser.open(out.resolve().as_uri())
    return out


def read(targets: list, selection: dict | None) -> tuple:
    """(snapshot, name) of a project, without writing or saving anything. `selection` is a
    snapshot's: the project is read the way that one was."""
    WARNINGS.clear()
    UNREAD.clear()
    asked = selection or {}
    spec = None
    if asked.get("filter"):
        ((mode, rules),) = asked["filter"].items()
        spec = FilterSpec(
            "", mode=mode, reports=rules["reports"], pages=rules["pages"], visuals=rules["visuals"]
        )
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        targets = expand([str(t) for t in targets])
        project = resolve(targets)
        rec = Recorder(False, keep_document=True)
        chosen = [asked.get(k) or [] for k in ("models", "reports", "workspaces")]
        rec.start(project, targets, Selection(*chosen, bool(asked.get("withReports")), asked.get("filter")))
        workspace = isinstance(project, Workspace)
        if workspace:
            project.names = labels(project.models, project.rel)
            project.names.update(labels([r for r, _m, _p in project.reports], project.rel))
            rlabels = {r: project.names[r] for r, _m, _p in project.reports}
            mlabels = {m: project.names[m] for m in project.models}
            models, reports, spaces = chosen
            select(project, mlabels, rlabels, models, reports, bool(asked.get("withReports")), spaces)
        WARNINGS.clear()
        _analyse(project, workspace, spec, rec)
    places = [Path(t).expanduser().resolve() for t in targets]
    return rec.doc, ", ".join(p.stem if p.is_file() else p.name for p in places)


def main(argv=None) -> int:
    """Runs the command line and returns the exit code.

    0: the page was written (or, with --embed, the table). 1: a file could not be read or written.
    2: the path does not lead to exactly one project, or --embed could not write the table.
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv[:1] in (["runs"], ["diff"], ["scan"], ["mcp"]) else None
    if argv[:1] == ["lineage"]:
        args = build_parser("trailsbi lineage").parse_args(argv[1:])
    else:
        args = None if command else build_parser().parse_args(argv)
    # A Windows console or pipe may not be able to show every character in a
    # project name; print a replacement character rather than stop.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    if command:
        try:
            if command == "diff":
                return diff_command(argv[1:], read)
            if command == "mcp":
                from .mcp_server import mcp_command  # noqa: PLC0415

                return mcp_command(argv[1:])
            return (runs_command if command == "runs" else scan_command)(argv[1:])
        except (ProjectError, HistoryError, DiffError, OutputError, SelectionError) as exc:
            print(f"\n{exc}", file=sys.stderr)
            return 2
        except OSError as exc:
            print(f"\nCould not finish: {exc}", file=sys.stderr)
            return 1
    try:
        if args.run is not None and args.no_save:
            raise HistoryError("--run and --no-save do not go together: a run has a name once it is saved.")
        run(
            expand(args.project),
            args.output,
            args.open,
            args.embed,
            models=args.model,
            reports=args.report,
            filter_file=args.filter,
            with_reports=args.with_reports,
            workspaces=args.workspace,
            split=args.split,
            save=not args.no_save,
            run_name=args.run,
            list_only=args.list,
        )
    except (ProjectError, EmbedError, PageError, HistoryError) as exc:
        print(f"\n{exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"\nCould not finish: {exc}", file=sys.stderr)
        return 1
    return 0
