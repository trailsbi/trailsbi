# SPDX-License-Identifier: Apache-2.0
"""Renders the self-contained HTML page.

The page is assembled from the files in ``web/``: ``page.html`` is the skeleton,
the design system in ``ds/``, ``styles.css``, ``shell.css``, ``lineage.css`` and
``views.css`` are inlined into its ``<style>`` (see ``styles()``) and the files in ``web/js/`` are
concatenated, in name order, into its one ``<script>``. Nothing is loaded from
the network when the page opens.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib.resources import files

from .brand import FAVICON, LOGO_SVG, LOGO_VB, MARK_SVG, MARK_VB, TAGLINE, VERSION
from .function_help import function_help
from .icons import icon_trees

_PLACEHOLDER = re.compile(r"__([A-Z]+)__")

# Small projects open in a blink, so the loading splash would only flash.
_SPLASH_NODES = 400
_SPLASH_BYTES = 800_000


def _read(name: str) -> str:
    return files(__package__).joinpath("web").joinpath(name).read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def page_template() -> str:
    """The page skeleton with its stylesheet and script inlined."""
    web = files(__package__).joinpath("web")
    scripts = sorted(
        (p for p in web.joinpath("js").iterdir() if p.name.endswith(".js")), key=lambda p: p.name
    )
    texts = (p.read_text(encoding="utf-8") for p in scripts)
    script = "".join(t if t.endswith("\n") else t + "\n" for t in texts)
    return _read("page.html").replace("__STYLES__", styles(), 1).replace("__SCRIPT__", script, 1)


def design_system() -> str:
    """The TrailsBI 2.0 design system, as trailsbi-design-system's build.py copies it into web/ds/: Inter
    (inside the CSS, so the page still loads nothing), then the tokens and base parts."""
    return _read("ds/trailsbi-fonts-inline.css") + _read("ds/trailsbi.css")


def web_text(name: str) -> str:
    """A file of ``web/``, such as ``ds/tool-bridge.css``."""
    return _read(name)


def styles() -> str:
    """Everything the Lineage page's <style> holds, in order. The design system comes first; the 1.9.x
    styles of the views not rebuilt yet follow, with the bridge that points their colour names at the 2.0
    tokens; then the 2.0 shell (app bar, sidebar, Appearance), and last the 2.0 Lineage view (its toolbar,
    map, cards, zoom and the Details pane)."""
    older = _read("styles.css") + _read("ds/tool-bridge.css")
    return design_system() + older + _read("shell.css") + _read("lineage.css") + _read("views.css")


def theme() -> str:
    """The page's colors and fonts, light and dark."""
    styles = _read("styles.css")
    return styles[: styles.index("/* The logo")]


def _json_for_script(value) -> str:
    """JSON that is safe inside a <script> element: no "<" can open or close a tag."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def page_data(G, pages, sections, meta, ai_rules=None, extra=None) -> str:
    """Everything the page shows, as the JSON it carries (and the TrailsBI visual reads).

    `extra` adds keys of its own: a workspace's overview items and their links.
    """
    edges = [[a, b, ", ".join(sorted(r for r in roles if r))] for (a, b), roles in G.edges.items()]
    data = {
        "nodes": list(G.nodes.values()),
        "edges": edges,
        "pages": pages,
        "health": sections,
        "ai": ai_rules or [],
        "meta": meta,
    }
    data.update(extra or {})
    data["fnhelp"] = function_help(data)
    return _json_for_script(data)


def render_html(G, pages, sections, meta, ai_rules=None, blob=None) -> str:
    """The finished page for one lineage graph and its findings."""
    if blob is None:
        blob = page_data(G, pages, sections, meta, ai_rules)
    big = len(G.nodes) > _SPLASH_NODES or len(blob) > _SPLASH_BYTES
    values = {
        "TITLE": meta["name"].replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;"),
        "ICONS": _json_for_script(icon_trees()),
        "FAVICON": FAVICON,
        "MARKVB": MARK_VB,
        "MARK": MARK_SVG,
        "LOGOVB": LOGO_VB,
        "LOGO": LOGO_SVG,
        "TAGLINE": TAGLINE,
        "VERSION": VERSION,
        "BOOT": "" if big else " hidden",
        "DATA": blob,
    }
    # One pass, so text inside a value (a model name, say) is never mistaken for a placeholder.
    return _PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), page_template())
