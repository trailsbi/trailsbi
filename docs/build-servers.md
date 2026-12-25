# Build servers

TrailsBI runs on a build server as it does on your machine: it needs Python 3.9 or later, no sign-in and no network. This is what is different there, and an example for GitHub Actions.

## What is different

- **No runs are saved** when `CI`, `TF_BUILD` or `GITHUB_ACTIONS` is set. So `trailsbi diff` needs two folders there: the old version and the new one. To save runs all the same, set `TRAILSBI_HISTORY` to the full path of a folder that stays.
- **Findings fail the build only when you ask.** TrailsBI ends with 0 when it did its work, whatever it found. With [`--fail-on`](#fail-the-build-when-something-breaks), `trailsbi diff` ends with 3 when what it found crosses a line.

| Exit code | When |
|---|---|
| 0 | It did what was asked, and no `--fail-on` condition was met |
| 1 | A file could not be read or written |
| 2 | The arguments are wrong, or there is nothing to work on |
| 3 | It did what was asked and wrote everything, but a `--fail-on` condition was met |

## The impact of a pull request

Check out both versions next to each other and compare them. This shows the report in the summary of the run:

```yaml
name: Impact
on: pull_request
permissions:
  contents: read
jobs:
  impact:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          path: old
      - uses: actions/checkout@v4
        with:
          path: new
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install trailsbi
      - run: trailsbi diff old new --md --json -o impact
      - run: cat impact.md >> "$GITHUB_STEP_SUMMARY"
```

When the repository holds one project, give `diff` its folder in both, such as `old/Sales` and `new/Sales`.

Markdown shows names and code from the project to everyone who can see the run. [Check for secrets](scan.md) first, and treat it like the project itself.

## Fail the build when something breaks

`--fail-on` ends `trailsbi diff` with exit code 3 when a condition is met, after the report is written, so the step fails and the report is still there to read:

```yaml
      - run: trailsbi diff old new --md -o impact --fail-on new-broken
```

Each condition that was met is printed on standard error, such as `--fail-on new-broken: 4 visuals and 2 measures break.` Repeat `--fail-on`, or separate conditions with commas: `--fail-on new-broken,new-error,readiness-drop:5`.

| Condition | Fails when |
|---|---|
| `new-broken` | This change breaks something: a visual, a measure, a relationship, anything [diff checks](impact.md#what-breaks) |
| `new-error`, `new-warning`, `new-info` | This change brings new Health findings of that severity or worse. `new-warning:3` fails at more than 3 |
| `readiness-drop` | Structural readiness falls. `readiness-drop:5` fails when it falls by more than 5 |
| `broken` | Anything is broken in the new version, also what was broken before |
| `error`, `warning`, `info` | The new version has Health findings of that severity or worse. `warning:10` fails at more than 10 |
| `readiness:75` | Structural readiness of the new version is below 75 |
| A rule's ID, such as `MISSING_FIELDS` | The new version has findings of that Health or AI Readiness rule. `MISSING_FIELDS:5` fails at more than 5 |

A number after a colon is a limit: `<` and `>` would be read by the shell. [The list of rules](https://trailsbi.com/rules/) has every rule with its ID, which is also the `rule` of each finding in [the diff's JSON](diff-json.md).

- A gate doesn't pass on what TrailsBI couldn't read. When a file couldn't be read, `new-broken`, `new-…`, `readiness-drop` and `broken` are met.
- When the two sides are of different selections (`--model`, `--report`, `--workspace`, `--filter`), findings and readiness aren't compared, so `new-error`, `new-warning`, `new-info` and `readiness-drop` are met.
- When there is no readiness score, because no AI Readiness rule could be checked, `readiness:N` and `readiness-drop` print a note and don't fail.
- When nothing changed since the last saved run, conditions on the change aren't met, and those on the new version are checked.
- A condition that isn't one stops `diff` with 2 before anything is read.

To fail on something `--fail-on` doesn't know, read the JSON. This step ends with 1 when the change breaks a visual:

```yaml
      - run: trailsbi diff old new --json -o impact.json
      - run: python -c "import json, sys; sys.exit(bool(json.load(open('impact.json', encoding='utf-8'))['summary']['broken'].get('visual')))"
```

The same works for the [security check](scan.md), which lists secrets in `findings`:

```yaml
      - run: trailsbi scan new --json -o scan.json
      - run: python -c "import json, sys; sys.exit(any(f['section'] == 'secret' for f in json.load(open('scan.json', encoding='utf-8'))['findings']))"
```

[The diff's JSON](diff-json.md) and [the scan's JSON](scan.md#the-json) describe what else is in them.

## A page for every commit

```
trailsbi lineage "$PWD" -o lineage.html
```

The page is one file that loads nothing, so you can publish it or keep it with the build. It shows the project as it is, so publish it only where the project may go.

## Without installing

Each [release](https://github.com/trailsbi/trailsbi/releases/latest) has the whole tool as one file. [Trust](https://trailsbi.com/trust/) shows how to check its SHA-256.

```
python trailsbi.pyz "$PWD" -o lineage.html
```
