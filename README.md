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

Python 3.9 or later, no other dependencies. [Setup](https://trailsbi.com/setup/)

## More ways to run it

- **AI agents:** `trailsbi mcp` lets Claude Code, GitHub Copilot and other agents ask TrailsBI where a field is used and what a change breaks. [MCP for agents](https://trailsbi.com/docs/agents/)
- **Fabric notebooks:** the Lineage and Scan of one or more Fabric workspaces, run by a notebook. [Python and notebooks](https://trailsbi.com/docs/python/)
- **Pull requests:** the [TrailsBI Diff action](https://github.com/trailsbi/trailsbi-action) comments on each pull request with what it breaks. [Build servers](https://trailsbi.com/docs/build-servers/)

## Privacy and security

TrailsBI reads metadata files only. It writes to your project only with `--embed`, and makes network
calls only from `trailsbi.fabric`. [Trust](https://trailsbi.com/trust/) has the details and
[SECURITY.md](https://github.com/trailsbi/trailsbi/blob/main/SECURITY.md) how to report a problem.

## Help shape what comes next

Use Power BI at work? Spend half an hour with the TrailsBI Team, bring the task you
dread, and shape what it does next. [Book a call](https://cal.com/trailsbi/design-partner) or read
what [design partners](https://trailsbi.com/design-partners/) get.

## Build from source

```
git clone https://github.com/trailsbi/trailsbi
cd trailsbi
pip install -e .
pip install pytest
python -m pytest
```

`python tools/build_pyz.py` writes `dist/trailsbi.pyz`, a single file that runs with `python trailsbi.pyz PROJECT`.

## Feedback

Bug reports, ideas and feedback are welcome: [CONTRIBUTING.md](https://github.com/trailsbi/trailsbi/blob/main/CONTRIBUTING.md) says how.

## Licence

Apache License 2.0. See [LICENSE](https://github.com/trailsbi/trailsbi/blob/main/LICENSE) and [NOTICE](https://github.com/trailsbi/trailsbi/blob/main/NOTICE).

<!-- mcp-name: io.github.trailsbi/trailsbi -->
