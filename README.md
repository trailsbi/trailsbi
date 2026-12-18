<p align="center">
  <a href="https://trailsbi.com"><img src="docs/images/readme-hero.jpg" width="100%" alt="TrailsBI: your 10x productivity tools for accelerated end-to-end Power BI development. Scan finds passwords, keys and typed data, Lineage shows where every field comes from and goes, Diff tells you what a change breaks."></a>
</p>

<p align="center">
  <a href="https://trailsbi.com"><b>Website</b></a>
  &nbsp;·&nbsp; <a href="https://trailsbi.com/setup/"><b>Get started</b></a>
  &nbsp;·&nbsp; <a href="https://trailsbi.com/docs/"><b>Docs</b></a>
  &nbsp;·&nbsp; <a href="https://trailsbi.com/samples/"><b>Sample Reports</b></a>
  &nbsp;·&nbsp; <a href="https://trailsbi.com/changelog/"><b>Changelog</b></a>
  &nbsp;·&nbsp; <a href="https://trailsbi.com/design-partners/"><b>Design Partners</b></a>
</p>

<p align="center"><sub>* Power BI is a trademark of Microsoft. TrailsBI is not affiliated with or endorsed by Microsoft.</sub></p>

## TrailsBI

Free tools for Power BI projects saved as PBIP (TMDL and PBIR files). Each one reads the project
on your machine and writes one HTML page you can open in any browser: no sign-in, no upload, no
telemetry.

| Tool | What it answers | Run it |
|---|---|---|
| [TrailsBI Lineage](https://trailsbi.com/lineage/) | Where every field comes from and where it goes, model health and AI readiness. | `trailsbi lineage` |
| [TrailsBI Scan](https://trailsbi.com/scan/) | Passwords, keys and typed data in your project, before you share it. | `trailsbi scan` |
| [TrailsBI Diff](https://trailsbi.com/diff/) | What a change breaks, before your users find out. | `trailsbi diff` |

## Get started

In Power BI Desktop, save your report as a Power BI project (**File > Save as > Power BI project (.pbip)**), then:

```
pip install trailsbi
trailsbi lineage "D:\Reports\Sales" --open
```

Python 3.9 or later, no other dependencies. [Setup](https://trailsbi.com/setup/) covers `uv`, running
without installing, and the fix when `trailsbi` is not recognized. Every guide and option is in the
[docs](https://trailsbi.com/docs/).

## TrailsBI MCP

`trailsbi mcp` lets Claude Code, GitHub Copilot and other AI agents ask TrailsBI how a measure is
calculated, where a field is used, what a change breaks and what a project shouldn't share, instead
of searching the files. `trailsbi mcp --install-skill` tells Claude Code when to use it.

```
claude mcp add --scope user trailsbi -- python -m trailsbi mcp
python -m trailsbi mcp --install-skill
```

[AI agents](https://github.com/trailsbi/trailsbi/blob/main/docs/agents.md) has the setup for Copilot and other clients.

## Privacy and security

TrailsBI reads metadata files only, makes no network calls and never writes to your project unless
you ask for it with `--embed`. [Trust](https://trailsbi.com/trust/) has the details and
[SECURITY.md](https://github.com/trailsbi/trailsbi/blob/main/SECURITY.md) how to report a problem.

## Help shape what comes next

Use Power BI at work? Spend half an hour with the TrailsBI Team, bring the task you
dread, and shape what it does next. [Book a call](https://cal.com/trailsbi/design-partner) or read
what [design partners](https://trailsbi.com/design-partners/) get.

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

<!-- mcp-name: io.github.trailsbi/trailsbi -->
