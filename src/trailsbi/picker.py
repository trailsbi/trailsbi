# SPDX-License-Identifier: Apache-2.0
"""The pages of a split run as one document for a notebook, with a picker to choose the model."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

# A notebook saves what a cell shows. Above this many characters only the first page goes in.
LIMIT = 10_000_000

_TITLE = re.compile(r"<title>(.*?)</title>", re.S)

_CSS = """
:root{--bar:#f8fafb;--ink:#13203B;--muted:#5c6a78;--rule:#cfd7df}
@media (prefers-color-scheme:dark){
:root{color-scheme:dark;--bar:#141d28;--ink:#e3e9f0;--muted:#97a5b4;--rule:#2e3c4c}
}
html,body{height:100%;margin:0}
body{display:flex;flex-direction:column;color:var(--ink);background:var(--bar);
  font:14px/1.45 "Segoe UI",system-ui,sans-serif}
.bar{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;
  padding:8px 12px;border-bottom:1px solid var(--rule)}
label{font-weight:600}
select{font:inherit;min-width:0;max-width:60%;padding:4px 6px}
.note{color:var(--muted)}
details{flex-basis:100%}
summary{cursor:pointer}
ul{max-height:140px;overflow:auto;margin:6px 0 0;padding-left:20px}
iframe{flex:1;min-height:0;width:100%;border:0}
"""

_JS = """
const pages = JSON.parse(document.getElementById("pages").textContent);
const pick = document.getElementById("pick");
function open() {
  // a new frame each time, so nothing of the page before stays
  const frame = document.createElement("iframe");
  frame.title = "TrailsBI: " + pick.selectedOptions[0].textContent;
  frame.srcdoc = pages[pick.selectedIndex];
  document.querySelector("iframe").replaceWith(frame);
  document.getElementById("at").textContent = pick.selectedIndex + 1 + " of " + pages.length;
}
pick.selectedIndex = 0;  // Firefox keeps the last choice on reload
pick.addEventListener("change", open);
open();
"""


def names(files: list) -> list:
    """What each page is of, from its title; the file's name where two pages have the same title."""
    titles = []
    for f in files:
        with f.open(encoding="utf-8") as page:
            m = _TITLE.search(page.read(20_000))
        titles.append(html.unescape(m.group(1)).rsplit(" – ", 1)[0] if m else f.stem)
    return [f.stem if titles.count(t) > 1 else t for f, t in zip(files, titles)]


def _document(bar: str, frame: str, tail: str = "") -> str:
    return (
        f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        f"<title>TrailsBI</title><style>{_CSS}</style></head>\n"
        f'<body><div class="bar">{bar}</div>{frame}{tail}</body></html>'
    )


def picker(files: list) -> str:
    """One document with every page; past LIMIT, the first page and the names of the others."""
    called = names(files)
    if sum(f.stat().st_size for f in files) <= LIMIT:
        texts = [Path(f).read_text(encoding="utf-8") for f in files]
        data = json.dumps(texts, ensure_ascii=False).replace("<", "\\u003c")
        options = "".join(f"<option>{html.escape(n)}</option>" for n in called)
        page = _document(
            f'<label for="pick">Model</label><select id="pick">{options}</select>'
            '<span class="note" id="at" aria-live="polite"></span>',
            "<iframe></iframe>",
            f'<script type="application/json" id="pages">{data}</script><script>{_JS}</script>',
        )
        if len(html.escape(page)) <= LIMIT:
            return page
    first = html.escape(files[0].read_text(encoding="utf-8"))
    others = "".join(f"<li>{html.escape(n)}</li>" for n in called[1:])
    return _document(
        f"<b>{html.escape(called[0])}</b>"
        f'<span class="note">1 of {len(files)}. All of them together are too large for a notebook. '
        "For another one, use <code>.show(&quot;Name&quot;)</code> on the result.</span>"
        f"<details><summary>The other models</summary><ul>{others}</ul></details>",
        f'<iframe title="TrailsBI: {html.escape(called[0])}" srcdoc="{first}"></iframe>',
    )
