<p align="center">
  <a href="https://trailsbi.com"><img src="docs/images/readme-hero.jpg" width="100%" alt="TrailsBI: End-to-end Data Lineage, Model Health and AI Readiness for Power BI. One report that maps every source, table, column, measure, visual and page, and tells you what to fix."></a>
</p>

<p align="center">
  <a href="https://trailsbi.com"><b>Website</b></a>
  &nbsp;·&nbsp; <a href="#get-started"><b>Get started</b></a>
  &nbsp;·&nbsp; <a href="https://trailsbi.com/docs/"><b>Docs</b></a>
  &nbsp;·&nbsp; <a href="https://trailsbi.com/samples"><b>Sample Reports</b></a>
  &nbsp;·&nbsp; <a href="https://www.youtube.com/watch?v=HQTlUTrLqag"><b>Demo video</b></a>
</p>

<p align="center"><sub>* Power BI is a trademark of Microsoft. TrailsBI is not affiliated with or endorsed by Microsoft.</sub></p>

## TrailsBI

TrailsBI is a suite of free tools for Power BI projects saved as PBIP (TMDL and PBIR files).
Each one reads the project on your machine and writes one self-contained HTML page you can
open in any browser: no sign-in, no upload, no telemetry.

| Tool | What it answers | Run it |
|---|---|---|
| [TrailsBI Lineage](#trailsbi-lineage) | Where every field comes from and where it goes, model health and AI readiness. | `trailsbi lineage` |
| [TrailsBI Scan](#trailsbi-scan) | Passwords, keys and typed data in your project, before you share it. | `trailsbi scan` |
| [TrailsBI Diff](#trailsbi-diff) | What a change breaks, before your users find out. | `trailsbi diff` |

<a href="https://www.youtube.com/watch?v=HQTlUTrLqag"><img src="docs/images/demo-poster.jpg" width="640" alt="Watch the TrailsBI demo on YouTube: what breaks if you change a measure, answered on Microsoft's Competitive Marketing Analysis sample"></a>

**[Watch the demo on YouTube](https://www.youtube.com/watch?v=HQTlUTrLqag)**: what breaks if you change a measure, answered on Microsoft's Competitive Marketing Analysis sample.

## TrailsBI Lineage

Where every field comes from and where it goes, model health and AI readiness, on one page.

```
trailsbi lineage "D:\Reports\Sales" --open
```

More on [trailsbi.com/lineage](https://trailsbi.com/lineage/).

### Lineage - Follow any field from source to visual

- Pick a column or measure and see every data source, table and measure it depends on, in navy.
- Everything built on it, down to the visuals and pages, lights up in teal.
- Compact cards for the whole picture, detailed cards with usage counts when you need them.
- Switch to **Graph** to see the whole lineage in graph view, from the sources in the middle through tables to pages and visuals.
- Measures we add in live-connected reports are also tracked and show apart from the model's.
- Point at any DAX or Power Query function in the code for its syntax, a short description and a link to Microsoft Learn.

<img src="docs/images/view-lineage.jpg" width="100%" alt="TrailsBI Lineage view on Microsoft's Human Resources sample">

<table>
<tr>
<td width="50%" valign="top">
<h3>Model - Every table, column, measure and relationship</h3>
<img src="docs/images/view-model.jpg" width="100%" alt="TrailsBI Model view on Microsoft's Retail Analysis sample">
</td>
<td width="50%" valign="top">
<h3>Reports - What each page and visual actually uses</h3>
<img src="docs/images/view-reports.jpg" width="100%" alt="TrailsBI Reports view on Microsoft's Regional Sales sample">
</td>
</tr>
<tr>
<td width="50%" valign="top">
<h3>Health - Best Practice Analyzer, without the setup</h3>
<img src="docs/images/view-health.jpg" width="100%" alt="TrailsBI Health view on Microsoft's Store Sales sample">
</td>
<td width="50%" valign="top">
<h3>AI Readiness - Is the model set up the way Copilot needs?</h3>
<img src="docs/images/view-ai-readiness.jpg" width="100%" alt="TrailsBI AI Readiness view on Microsoft's Competitive Marketing Analysis sample">
</td>
</tr>
</table>

## TrailsBI Scan

Passwords, keys and typed data in your project, before you share it.

```
trailsbi scan "D:\Reports\Sales"
```

More on [trailsbi.com/scan](https://trailsbi.com/scan/).

## TrailsBI Diff

What a change breaks, before your users find out: what changed since the last run, or between two
versions, and which measures, visuals and pages break.

```
trailsbi diff "D:\Reports\Sales"
```

More on [trailsbi.com/diff](https://trailsbi.com/diff/).

## Get started

1. In Power BI Desktop, save your report as a Power BI project: **File > Save as > Power BI project (.pbip)**.
2. Install TrailsBI (Python 3.9 or later, no other dependencies):

   ```
   pip install trailsbi
   ```

   Or

   ```
   uv tool install trailsbi
   ```

3. Run TrailsBI Lineage on your project:

   ```
   trailsbi lineage "D:\Reports\Sales\Sales.pbip" --open
   ```

   This writes one HTML page to the current folder and opens it.

`trailsbi "D:\Reports\Sales"` still works: it's short for `trailsbi lineage "D:\Reports\Sales"`.

`trailsbi` is not recognized? [Support](https://trailsbi.com/support/) has the one-minute fix for Windows. To run it without installing, download `trailsbi.pyz` from the [latest release](https://github.com/trailsbi/trailsbi/releases/latest): `python trailsbi.pyz lineage "D:\Reports\Sales"`.

## What else it does

```
trailsbi lineage "D:\Git\Sales workspace"            every report and model of a folder on one page
trailsbi lineage "D:\Reports\Sales" --embed          the same views inside Power BI
trailsbi diff "D:\Reports\Sales"                     what changed since the last run, and what breaks
trailsbi scan "D:\Reports\Sales"                     passwords, keys and typed data in the project's files
trailsbi runs "D:\Reports\Sales"                     the runs saved on your machine
```

| In the [docs](https://trailsbi.com/docs/) | |
|---|---|
| [Your first report](https://trailsbi.com/docs/first-report/) | Run it, and find your way around the page |
| [Workspaces](https://trailsbi.com/docs/workspaces/) | Several reports and models, or several workspaces, on one page |
| [Leave pages out](https://trailsbi.com/docs/cleanup/) | Test pages and debug visuals, with Cleanup and `--filter` |
| [Show it in Power BI](https://trailsbi.com/docs/embed/) | `--embed` and the [TrailsBI visual](https://github.com/trailsbi/trailsbi-visual) |
| [Saved runs](https://trailsbi.com/docs/saved-runs/) | Name, list and delete them, or turn them off |
| [Compare versions](https://trailsbi.com/docs/diff/) | What a change breaks, before your users find out |
| [Security check](https://trailsbi.com/docs/scan/) | What to look for before you share a report |
| [Build servers](https://trailsbi.com/docs/build-servers/) | The impact of a pull request, in your pipeline |
| [Commands](https://trailsbi.com/docs/commands/) | Every option |

## Privacy and security

- Reads metadata files only. Never opens `cache.abf` or any imported data.
- Makes no network calls and sends no telemetry.
- Read-only: never writes to your project files, except when you ask for it with `--embed`.
- The page is one HTML file with no external scripts, fonts or images.
- Saves each run in your user profile, to compare with later. `TRAILSBI_HISTORY=off` turns that off.

The page and the saved runs show the project as it is, with what someone typed into it, such as a password. Run `trailsbi scan` before you share one. See [SECURITY.md](https://github.com/trailsbi/trailsbi/blob/main/SECURITY.md) for details.

## Develop

```
git clone https://github.com/trailsbi/trailsbi
cd trailsbi
python -m pip install -e . pytest "ruff==0.16.10"
python -m pytest
ruff check . && ruff format --check .
```

The page script is also linted with the rules Microsoft applies to Power BI custom visuals:
`npm install --no-save eslint@9 eslint-plugin-powerbi-visuals && npx eslint src/trailsbi/web/js`.

[CONTRIBUTING.md](https://github.com/trailsbi/trailsbi/blob/main/CONTRIBUTING.md) explains how the code is laid out.

## Licence

Apache License 2.0. See [LICENSE](https://github.com/trailsbi/trailsbi/blob/main/LICENSE) and [NOTICE](https://github.com/trailsbi/trailsbi/blob/main/NOTICE).

## Trademarks

Power BI is a trademark of Microsoft. TrailsBI is not affiliated with or endorsed by Microsoft.
