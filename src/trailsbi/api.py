# SPDX-License-Identifier: Apache-2.0
"""TrailsBI from Python: notebooks, scripts and the MCP server call these.

Each function runs the same command as the command line and returns a :class:`Result` with what it
wrote, so a notebook shows the same page and a build gets the same JSON::

    import trailsbi
    page = trailsbi.lineage("/lakehouse/default/Files/Sales")
    page.show()                       # in a notebook
    impact = trailsbi.diff("old", "new", fail_on="new-broken")
    impact.json["broken"]

Nothing here talks to the network: :mod:`trailsbi.fabric` does that, and only when asked.
"""

from __future__ import annotations

import html as _html
import io
import json
import re
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from pathlib import Path

from .picker import names, picker

__all__ = ["Result", "TrailsBIError", "diff", "lineage", "scan"]

_WROTE = re.compile(r"^Wrote (?:(\d+) pages to )?(.+?)\s*$", re.M)


class TrailsBIError(RuntimeError):
    """The command could not do its work: the arguments are wrong, or a file could not be read."""

    def __init__(self, message: str, result: Result):
        super().__init__(message)
        self.result = result


@dataclass
class Result:
    """What one run of a command did: its exit code, what it printed, and the files it wrote."""

    command: str
    exit_code: int
    output: str
    files: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """It did its work. Exit code 3 counts too: a --fail-on condition was met, and it wrote everything."""
        return self.exit_code in (0, 3)

    @property
    def failed_on(self) -> bool:
        """A --fail-on condition was met (exit code 3)."""
        return self.exit_code == 3

    def file(self, suffix: str) -> Path | None:
        """The first file written with this extension, such as ".html" or ".json"."""
        return next((f for f in self.files if f.suffix.lower() == suffix), None)

    @property
    def html_path(self) -> Path | None:
        return self.file(".html")

    @property
    def html(self) -> str:
        """The page, as one self-contained HTML document ("" when none was written)."""
        p = self.html_path
        return p.read_text(encoding="utf-8") if p else ""

    @property
    def json(self) -> dict | None:
        """The JSON report of diff or scan, or None when none was written."""
        p = self.file(".json")
        return json.loads(p.read_text(encoding="utf-8")) if p else None

    @property
    def markdown(self) -> str:
        p = self.file(".md")
        return p.read_text(encoding="utf-8") if p else ""

    def _pages(self, model: str | None = None) -> list:
        """The pages written, or the one of this model."""
        pages = [f for f in self.files if f.suffix.lower() == ".html"]
        if model is None:
            return pages
        called = names(pages)
        want = model.casefold()
        for page, name in zip(pages, called):
            if want in (name.casefold(), page.stem.casefold()):
                return [page]
        raise TrailsBIError(f'No page of "{model}". Pages: {", ".join(called) or "none"}', self)

    def iframe(self, height: int = 900, model: str | None = None) -> str:
        """The page inside an <iframe>, so a notebook can show it without mixing it into its own page.

        After split=True it holds every page, with a picker; model shows the page of one model.
        """
        pages = self._pages(model)
        page = picker(pages) if len(pages) > 1 else pages[0].read_text(encoding="utf-8") if pages else ""
        return (
            f'<iframe srcdoc="{_html.escape(page, quote=True)}" '
            f'style="width:100%;height:{int(height)}px;border:0" title="TrailsBI"></iframe>'
        )

    def _repr_html_(self) -> str:  # Jupyter shows a Result as its page
        return self.iframe() if self.html_path else f"<pre>{_html.escape(self.output)}</pre>"

    def show(self, model: str | None = None, height: int = 900) -> None:
        """Shows the page in a notebook: Fabric's and Synapse's displayHTML, else Jupyter's display.

        After split=True it shows every page, with a picker; show("Sales") shows the page of one model.
        """
        if isinstance(model, int):  # show(600), as in 1.9.3 and 1.9.4
            model, height = None, model
        show(self, height, model)

    def __repr__(self) -> str:
        names = ", ".join(f.name for f in self.files) or "no files"
        return f"<TrailsBI {self.command}: exit code {self.exit_code}, {names}>"


def show(result: Result, height: int = 900, model: str | None = None) -> None:
    """Shows a result's page in the notebook it runs in."""
    pages = result._pages(model)
    if not pages:
        print(result.output)
        return
    try:
        from IPython import get_ipython  # noqa: PLC0415
    except ImportError:  # not a notebook: say where the pages are
        for page in pages:
            print(f"The page is at {page}")
        return
    shell = get_ipython()
    display_html = (getattr(shell, "user_ns", None) or {}).get("displayHTML")
    if display_html:  # Fabric and Synapse notebooks
        display_html(result.iframe(height, model))
        return
    from IPython.display import display  # noqa: PLC0415

    # Not HTML(): it warns about an <iframe>, above the page and with a path of this computer.
    display({"text/html": result.iframe(height, model)}, raw=True)


# ------------------------------------------------------------------------------- the commands


def _paths(projects) -> list:
    if isinstance(projects, (str, Path)):
        projects = [projects]
    return [str(p) for p in projects]


def _names(flag: str, values) -> list:
    if not values:
        return []
    if isinstance(values, str):
        values = [values]
    out = []
    for v in values:
        out += [flag, v]
    return out


def _out(output) -> str:
    """The folder to write into: the one given, or a new one that is kept, so the files stay readable."""
    folder = Path(output) if output else Path(tempfile.mkdtemp(prefix="trailsbi-"))
    folder.mkdir(parents=True, exist_ok=True)
    return str(folder) + "/"


def _run(command: str, argv: list, check: bool) -> Result:
    from .cli import main  # noqa: PLC0415 - imported here: the CLI imports this package

    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(buf):
        try:
            code = main(argv)
        except SystemExit as exc:  # argparse refused the arguments
            code = exc.code if isinstance(exc.code, int) else 2
    text = buf.getvalue()
    # --split names each page, then says "Wrote 2 pages to" their folder: that line isn't a file
    files = [Path(m.group(2)) for m in _WROTE.finditer(text) if not m.group(1)]
    result = Result(command, code, text, files)
    if check and not result.ok:
        last = [line for line in text.strip().splitlines() if line.strip()][-1:] or ["no output"]
        raise TrailsBIError(f"trailsbi {command} ended with exit code {code}: {last[0]}", result)
    return result


def lineage(
    *projects,
    output=None,
    model=None,
    report=None,
    workspace=None,
    with_reports: bool = False,
    split: bool = False,
    save: bool = False,
    check: bool = True,
) -> Result:
    """TrailsBI Lineage: one page with the lineage, model, reports, health and AI readiness.

    projects: .pbip files or folders, as on the command line (default: the current folder).
    output: the folder to write into (default: a new temporary folder that is kept).
    model, report, workspace: names to build, each a string or a list, with * wildcards.
    save: keep this run in the run history (off by default, unlike the command line).
    check: raise TrailsBIError when it could not do its work, instead of returning the Result.
    """
    argv = ["lineage", *(_paths(projects) or ["."]), "-o", _out(output)]
    argv += _names("--model", model) + _names("--report", report) + _names("--workspace", workspace)
    argv += ["--with-reports"] * with_reports + ["--split"] * split + ([] if save else ["--no-save"])
    return _run("lineage", argv, check)


def scan(*projects, output=None, model=None, report=None, workspace=None, check: bool = True) -> Result:
    """TrailsBI Scan: passwords, keys and typed data in a project's files. Writes the page and the JSON."""
    argv = ["scan", *(_paths(projects) or ["."]), "-o", _out(output), "--html", "--json"]
    argv += _names("--model", model) + _names("--report", report) + _names("--workspace", workspace)
    return _run("scan", argv, check)


def diff(old, new=None, output=None, fail_on=None, check: bool = True) -> Result:
    """TrailsBI Diff: what changed between two versions, and what breaks. Writes the page, JSON and Markdown.

    old, new: two projects or folders, or saved runs ("run:3"). With new left out, old is compared
    with the latest saved run that differs, as on the command line.
    fail_on: --fail-on conditions, a string or a list, such as "new-broken" or ["new-error", "warning:10"].
    The Result's failed_on says whether one was met.
    """
    sides = [str(old)] + ([str(new)] if new is not None else [])
    argv = ["diff", *sides, "-o", _out(output), "--html", "--md", "--json"]
    if fail_on:
        argv += _names("--fail-on", [fail_on] if isinstance(fail_on, str) else list(fail_on))
    return _run("diff", argv, check)
