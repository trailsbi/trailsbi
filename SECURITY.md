# Security

Trails for Power BI is built so that it can be approved without a security review of a vendor: it is a small, readable Python package with no dependencies beyond the standard library. It runs locally and touches nothing it does not need.

## What it reads

- Semantic model metadata: TMDL folders, `model.bim`, `definition.pbism`, `modelReference.json`
- Report metadata: PBIR folders, legacy `report.json`, `definition.pbir`
- Power Query (M) expressions and DAX formulas, as text

## What it never touches

- `cache.abf` or any other file holding imported data — row-level data is never read
- The Power BI Service, XMLA endpoints or any tenant API
- Gateways and the credentials Power BI stores. A password that someone typed into the project's files is part of what it reads

## What it does not do

- No network calls of any kind, and no telemetry. A path in a project that leads to another machine (`\\server\share`) isn't opened, unless the project you point TrailsBI at is on that share itself
- No installation, registry changes or admin rights
- No writes to your project's files. A report is written in the folder you run TrailsBI in, unless `-o` says where, so it's in the project's folder only when you run it there. The only files it creates are the HTML page and the reports of `diff` and `scan`, at the paths you choose, and the saved runs (below) in your user profile. 
- The one exception is `--embed`, which you run on purpose: it writes the hidden `TrailsBI` table (one `.tmdl` file and a `ref table` line in `model.tmdl`, or one table in `model.bim`) and touches nothing else. It also adds the TrailsBI page (one page folder, one line in `pages.json`), the TrailsBI visual (`CustomVisuals/<id>/`) and its entry in the report's `report.json`

## The output

One self-contained HTML file. It loads no external scripts, fonts or images, and its Content-Security-Policy blocks network access from the page itself.

The pages of `diff` and `scan` have no script and load nothing. The lineage page and diff's page have links to trailsbi.com, such as its design partner page. Nothing is sent unless you click one.

**The page, saved runs and diffs show the project as it is** Imported data is never read, but what someone typed into the project is shown: rows in queries, values picked in filters, role members, and passwords and keys in code, addresses and connection strings. Run `trailsbi scan` before you share any of them.

`trailsbi scan` writes a report of the secrets it recognizes. It shows only the first two characters of each. It can't recognize every one: see [docs/scan.md](docs/scan.md).

## Saved runs

Each run saves a snapshot in your user profile, to compare with later: in `%LOCALAPPDATA%\TrailsBI\runs` on Windows, `~/Library/Application Support/TrailsBI/runs` on macOS and `~/.local/share/trailsbi/runs` on Linux. It holds everything in the project's report and model files. Next to it are the project's folder, the time, a hash of the run, and the Git commit and branch, read from `.git` without running Git. On macOS and Linux only you can read the files; on Windows they have your profile's permissions.

- `diff` checks the hash, and doesn't use a run that was changed after it was saved.
- Nothing is sent anywhere, and nothing is written into the project
- The latest 20 unnamed runs of a project and selection are kept (and 20 incomplete ones), and named runs until you delete them
- `trailsbi runs --all --delete all` deletes everything, `--no-save` skips one run, and `TRAILSBI_HISTORY=off` turns it off

## Verifying a download

Each release lists SHA-256 checksums for `trailsbi.pyz` and the wheel. On Windows:

```
certutil -hashfile trailsbi.pyz SHA256
```

On macOS or Linux:

```
shasum -a 256 trailsbi.pyz
```

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting on this repository (Security tab →
Report a vulnerability) rather than a public issue.
