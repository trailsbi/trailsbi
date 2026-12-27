# TrailsBI 2.0 design system in code

One style file for the 2.0 tool and trailsbi.com. Step 1 of the move to TrailsBI 2.0 (26 Dec 2026).

## What is here

| File | What it is |
| --- | --- |
| `src/tokens.json` | Every value: colours (light and dark), fonts, type styles, spacing, radius, shadows, motion, sizes. The one place to change a value. |
| `src/components.css` | The base parts, written only in tokens. |
| `src/fonts/` | Inter, latin, variable weight 100 to 900 (from the @fontsource-variable/inter 6.0.0 package), and its SIL Open Font License. |
| `src/tool-bridge.css` | Optional, for the move only: points the 1.9.x tool's own colour names at the 2.0 tokens. |
| `build.py` | Makes `assets/` and `preview.html` from `src/`. |
| `assets/trailsbi.css` | Tokens and base parts in one file: the file the tool and the site use. |
| `assets/trailsbi-tokens.css` | The tokens alone. |
| `assets/trailsbi-fonts-inline.css` | Inter inside the CSS (about 63 KB), for the tool's offline report. |
| `assets/trailsbi-fonts.css`, `assets/fonts/` | Inter as a file, for the website. `fonts/OFL.txt` is its licence. |
| `assets/icons.svg` | The tool's own icons and logo as an SVG sprite (`#tb-i-<name>`, `#tb-logo`, `#tb-mark`). |
| `preview.html` | Every token and base part, light and dark side by side, with a Colour / Mono switch. |

Build, from this folder:

    python3 build.py --tool PATH/TO/trailsbi

`--tool` is a checkout of trailsbi/trailsbi. The icons and logo are read from `src/trailsbi/icons.py` and `brand.py` there (parsed, not imported), so the 2.0 icons are the tool's icons. Without `--tool` only the CSS is built.

## Where it comes from

Three references set the look of 2.0: the TrailsBI Design System, the tool mockups and the site mockups. Token names and component names follow the design system. Values follow the boards, because they are the newer, approved drawings. Where the two disagree:

| Thing | Design system file | Boards (used) |
| --- | --- | --- |
| Button radius, border | 10px, control border, layered shadow | 8px, hairline border, no shadow |
| Icon stroke | 2px | 1.75 (a token: `--tb-icon-stroke`) |
| Sidebar | 240px, grey current item, Appearance in the sidebar footer | 232px, white current item with a ring, Appearance in the app bar |
| KPI tile | 14px radius, 28px number | 12px radius, 26px number (22px in Summary) |
| Focus ring | teal | text-emphasis |
| Code blocks | inverted (light in dark theme) | dark in both themes |
| Dark danger-subtle, warning-subtle | #3A1416, #3A2A0B | #3B1518, #3A2A0C |

Added beyond the design system file: calculation group, semantic model and report entity colours; line, hatch, scrollbar and code tokens; `text-inverted-subtle` for the closing band; the tool parts the boards draw (app bar, Details pane, nodes, rows, field chips, rule rows, zoom, Cleanup bar) and the site parts (top nav, product window, plain card, band, docs layout, reading text, footer).

## Names

- Custom properties are the design system's names with a `--tb-` prefix: `--tb-surface`, `--tb-text-emphasis`, `--tb-entity-measure`. The prefix keeps them apart from the 1.9.x tool's `--brand` (teal there, near-black in 2.0) and the site's `--paper` and `--ink`, so 2.0 can move in one view at a time.
- Classes start with `tb-` and follow the design system where it has the part: `tb-btn`, `tb-badge`, `tb-segment`, `tb-nav`, `tb-node`, `tb-kpi`, `tb-table`, `tb-callout`, `tb-code`, `tb-card`, `tb-topnav`, `tb-enter`.
- Entity colour reaches a part through `--k`, set with a `tb-entity--<kind>` class. `tb-entity` on an icon colours it. `tb-node` and `tb-row` draw the 3px stripe from it.

## Themes and Mono

- Light is the default. Dark follows the system setting until `data-theme="light"` or `"dark"` is set on `<html>`, which is what the tool's switch already does.
- `data-theme` also works on any element, so one page can show both (the preview does).
- `data-icons="mono"` on `<html>` turns every entity colour into the secondary text colour and card stripes into the border. Lines, selection, warnings and the hatch keep their colour.

## Using it in the tool (steps 2 to 4)

Step 2 (the shell) is done: `render.styles()` inlines `assets/trailsbi-fonts-inline.css`, `trailsbi.css`, the
1.9.x `styles.css`, `tool-bridge.css` and the tool's own `web/shell.css`, from copies in
`src/trailsbi/web/ds/` that `build.py --tool` writes (a test checks they match). Both pages' policies allow
`font-src data:`. Lineage, Scan and Diff share the app bar; Lineage has the sidebar.

Step 3, first part (Lineage, Scan and Diff) is done too: the Lineage map, its toolbar, cards, lines, zoom, graph controls and
the Details pane follow the Lineage, Controls, Cards, Canvas and Details pane boards (`web/lineage.css`, with the card sizes
and block headings in `web/js/02-graph-state.js` and `03-layout.js`); the Details pane is restyled only, its markup unchanged.
Scan and Diff follow their boards with the `tb-kpi`, `tb-table` and `tb-panel` parts, and names in Diff carry their kind's icon.

Step 3, second part: Model (list, code and diagram), Reports with Cleanup, Health, AI readiness and Summary follow their boards, through `web/views.css` on the views' existing markup, with small markup changes only: Health's severity tiles, the AI readiness ring, Summary's primary Copy summary, and code blocks one step under their row.

Step 3, board review (27 Dec 2026), Adnaan's calls:
- Lineage opens at 100%. The boards open there too.
- Diagram: each semantic model is its own outer card, like a table in Model Details and a report in Reports. Its header holds the name, the counts and that model's Export. A diagram wider than the pane scrolls inside its card, so the header and Export stay in view.
- Diagram Details pane, with nothing selected: the Legend under the hint (active and inactive lines, many and one sides, the key icon).
- Cleanup marks are checkboxes on report headers, page cards, visual rows and the visuals in the page layout. A marked box shows a red cross (`--tb-danger-emphasis`) under Leave out marked and a green tick (`--tb-success`) under Keep only marked. A box marked through its report or page is paler and can't be changed on its own. Left-out items stay hatched, and a left-out visual in the layout says "Left out".
- Workspace cards: 264 by 84px (36px when Compact), rounded 10px with the kind's 3px stripe, 16px apart in columns 120px apart. The footer shows what the card reads from and what uses it, one step away, or a report's pages and visuals. Tables, columns and measures are in the Details pane. Actions (Show in Model or the report pages, then Open in Lineage) show on hover. The Details pane has a Legend heading, with a dashed box for a model from another workspace.

Rules from the first review of step 3 (27 Dec 2026), also on the Cards board and in the design system's LineageNode and Antipatterns pages:

- A card or row action (Show in Model, Show in Reports) uses the sidebar icon of the view it opens, the same glyph drawn the same way.
- Style a button's own background with `> rect`, never every `rect` inside it: an icon's own rectangles must keep their corners and fill.
- A control that shows only on hover keeps its room at all times. In Compact, a visual's type and the name end before the open icon.
- How to fix on a Health or AI readiness rule is a wrench icon button (its tooltip and label say How to fix), one of the row's hover actions: it shows on hover, and all the time when View options' Actions on hover is off.
- A rule's count goes with it: shown on hover (or always when Actions on hover is off), in the subtle text colour.
- A divider has the same gap on both sides, equal to the gap between its neighbours (8px in the card footer). In the card footer it runs the full height, from the footer's top line to the card's edge, in the same colour as that line.
- Every kind of card counts what depends on it after the divider; data sources and parameters count queries and tables.
- Left out in Cleanup means the `tb-left-out` hatching and nothing else (no strike-through, no red outline), page previews included.
- Mono greys every entity colour (icons, stripes, type buttons) whichever way the theme was set, a dark system setting included: the mono block is `:root[data-icons="mono"]` so it outranks the system-dark block. Check Mono with the system in dark mode, not only with Dark picked.

1. Inline `assets/trailsbi.css` in the page next to `styles.css`, the way `render.py` inlines `styles.css` today. Add `tool-bridge.css` after it while old views remain.
2. Put `tb-root` on `<body>`. Rebuild the shell (app bar, sidebar, content panel), then each view, with the `tb-` parts.
3. The Lineage details pane keeps its 1.9.x markup, so the 1.9.6 work (Docked / Popup) can land as 2.0.1 without a clash. Restyle it through the bridge and CSS on its existing classes only.
4. Icons: the tool's `icon()` keeps drawing from `icons.py`. Add `tb-icon` (and `tb-entity` for kind colour) so the stroke comes from the token.
5. Fonts: Inter goes inside the report, so it still loads nothing. Inline `assets/trailsbi-fonts-inline.css` ahead of `trailsbi.css`. The page's Content-Security-Policy (in `web/page.html` and `pages.py`) then needs `font-src data:`; without it the browser refuses the font and falls back to Segoe UI. Ship `fonts/OFL.txt` with the package, as the licence asks. Characters outside latin, and the display headings (Plus Jakarta Sans is not embedded), fall back to Inter or the system font.

A quick check: the 1.9.5 Shop sample with `trailsbi.css` and `tool-bridge.css` added draws with the 2.0 colours in light and dark, and nothing else changes. With the inline font and `font-src data:` added too, it draws in Inter.

## Using it on trailsbi.com (step 6)

The site is the trailsbi/trailsbi.com repo (Eleventy). Its own tokens are in `src/assets/css/tokens.css`, dark only.

1. Copy `assets/trailsbi.css` and `assets/icons.svg` into `src/assets/`. Link the CSS before `base.css` while pages move over.
2. Link `assets/trailsbi-fonts.css` for Inter (with `assets/fonts/`). Self-host Plus Jakarta Sans and JetBrains Mono with the site's `tools/subset-fonts.py`, as it does for Outfit today.
3. Swap pages over to the `tb-` parts, home and product pages first, then the 18 page layouts.
4. Update `DESIGN.md` there: the site gets light and dark, and the old "item-type colours, keep in sync with the report" rule becomes "both use `--tb-entity-*` from one file".
