# Python and notebooks

`import trailsbi` runs Lineage, Scan and Diff from Python, and says where a field is used. Scripts, notebooks and the [MCP server](agents.md) use it, and `trailsbi.fabric` reads a Fabric or Power BI workspace into a folder first, so a Fabric notebook can show the TrailsBI page of a whole workspace.

## From Python

```python
import trailsbi

page = trailsbi.lineage("D:/Git/Sales workspace")
page.html_path  # the page it wrote

found = trailsbi.scan("D:/Reports/Sales")
found.json["findings"]

impact = trailsbi.diff("old", "new", fail_on="new-broken")
impact.json["broken"], impact.failed_on
```

Each runs the same command as the command line and returns a result with the `files` it wrote, the `exit_code` and the `output` it printed. `html`, `json` and `markdown` read the files back. Without `output=`, the files go into a new temporary folder that is kept.

| Function | What you get |
|---|---|
| [`trailsbi.lineage(*projects)`](#lineage-options) | The Lineage page |
| [`trailsbi.scan(*projects)`](#scan-options) | The Scan page and its [JSON](scan.md#the-json) |
| [`trailsbi.diff(old, new)`](#diff-options) | The Diff page, Markdown and [JSON](diff-json.md) |
| [`trailsbi.where_used(project, name)`](#where-used) | Where a field is used, as text. It writes no files |

Options go after the projects, by name: `trailsbi.lineage("D:/Git/Sales workspace", model="Sales*")`.

When the command can't do its work, such as a folder that isn't there, it raises `trailsbi.TrailsBIError`, whose `result` holds what it printed. Pass `check=False` to get the result back instead. A `--fail-on` condition that was met doesn't raise: `failed_on` is true and the files are written.

## Lineage options

```python
import trailsbi

folder = "D:/Git/Sales workspace"

# The models whose name starts with Sales, and every report on them
trailsbi.lineage(folder, model="Sales*", with_reports=True)

# Two reports, into a folder of your choice
trailsbi.lineage(
    folder,
    report=["Margin Check", "Monthly Sales"],
    output="D:/Lineage pages",
)

# Reports and models that are in different folders
trailsbi.lineage("D:/Git/Sales Reports", "D:/Git/Sales Datasets")

# One page per semantic model
trailsbi.lineage(folder, split=True, output="D:/Lineage pages")

# Keep this run, so Diff can compare with it later
trailsbi.lineage(folder, save=True)
```

| Option | What it does | Default |
|---|---|---|
| `output` | The folder to write into. It's made if it isn't there | A new temporary folder |
| `model` | Builds these semantic models | All |
| `report` | Builds these reports | All |
| `workspace` | Builds the reports and models of these workspaces | All |
| `with_reports` | `True` also builds every report on the chosen models | `False` |
| `split` | `True` writes [one page per semantic model](workspaces.md#one-page-per-model) | `False` |
| `save` | `True` keeps this run in the [saved runs](saved-runs.md). The command line saves unless you say `--no-save` | `False` |
| `check` | `False` returns the result when it fails, instead of raising an error | `True` |

`model`, `report` and `workspace` each take one name or a list, and `*` and `?` are wildcards. [Build part of a folder](workspaces.md#build-part-of-a-folder) says what counts as a name.

## Scan options

```python
import trailsbi

# One report
trailsbi.scan("D:/Git/Sales workspace", report="Margin Check")

# Two models, into a folder of your choice
found = trailsbi.scan(
    "D:/Git/Sales workspace",
    model=["Sales", "Finance*"],
    output="D:/Scans",
)
found.json["findings"]
```

`output`, `model`, `report`, `workspace` and `check` work as for [Lineage](#lineage-options).

## Diff options

```python
import trailsbi

# Two folders, with the report in a folder of your choice
trailsbi.diff("D:/Sales before", "D:/Sales after", output="D:/Impact")

# Say whether the change crosses a line
impact = trailsbi.diff(
    "D:/Sales before",
    "D:/Sales after",
    fail_on=["new-broken", "warning:10"],
)
if impact.failed_on:
    print(impact.output)

# A project against its last saved run that differs
trailsbi.diff("D:/Reports/Sales")

# A saved run against the project as it is now
trailsbi.diff("run:3", "D:/Reports/Sales")
```

| Option | What it does | Default |
|---|---|---|
| `old`, `new` | Two projects or folders, or [saved runs](saved-runs.md) such as `run:3` or `run:last`. With one project, it's compared with its last saved run that differs | `new` can be left out |
| `output` | The folder to write into. It's made if it isn't there | A new temporary folder |
| `fail_on` | One condition or a list, as for [`--fail-on`](build-servers.md#fail-the-build-when-something-breaks). `failed_on` says whether one was met | None |
| `check` | `False` returns the result when it fails, instead of raising an error | `True` |

## Where used

```python
import trailsbi

used = trailsbi.where_used("D:/Reports/Sales", "Sales[Total Sales]")
print(used)
used.found  # one entry for each object with that name
```

`name` is a measure, column, table or query: `Total Sales`, or `Sales[Total Sales]` when several tables have one. The answer has its DAX or Power Query, its properties, where it's used and what it comes from.

## In a notebook

`page.show()` shows the page in the notebook: with `displayHTML` in Fabric and Synapse, and as an output in Jupyter and VS Code. The page sits in a frame of its own, so it doesn't mix with the notebook.

With `split=True` it shows every page, with a picker at the top to choose the model:

```python
pages = trailsbi.lineage(folder, split=True)
pages.show()  # all of them, with the picker
pages.show("Sales")  # only the page of Sales
```

## A Fabric workspace

`trailsbi.fabric.download` reads the workspace's semantic models and reports with the Fabric REST API, and writes them into a folder the way Fabric's Git integration does: TMDL and PBIR, one `.SemanticModel` and one `.Report` folder each. Reports are pointed at the models it read, so the page joins them.

```python
%pip install trailsbi
```

```python
import trailsbi
from trailsbi import fabric

folder = fabric.download("Sales")  # a workspace's name or ID; empty: the notebook's own
trailsbi.lineage(folder).show()
trailsbi.scan(folder).show()
```

In a Fabric notebook it signs in as you. Elsewhere, give it a token for `https://api.fabric.microsoft.com`, or a function that returns one: `fabric.download("Sales", token=...)`.

```python
# The models whose name starts with Sales and one report, into the lakehouse
folder = fabric.download(
    "Sales",
    "/lakehouse/default/Files/Sales",
    models="Sales*",
    reports=["Margin Check"],
)
```

| Option | What it does | Default |
|---|---|---|
| `workspace` | A workspace's name or ID, or a list for [several](#several-workspaces) | The notebook's own |
| `folder` | Where to write. It gets a subfolder named after the workspace | A new temporary folder |
| `models`, `reports` | Reads only the items named: one name or a list, with `*` wildcards. With one of the two alone, only that kind is read | All |
| `token` | A token for the Fabric API, or a function that returns one | The notebook's sign-in |
| `wait` | How many seconds to wait for Fabric to hand over an item | `600` |
| `quiet` | `True` prints nothing while it reads | `False` |

### Several workspaces

Reports and the models they use are often in different workspaces. Give a list, and Lineage follows each field from the model in one workspace to the reports in the others:

```python
folder = fabric.download(["", "Shared models", "Finance*"])  # this one, another, and all named Finance…
trailsbi.lineage(folder).show()
```

`""` is the notebook's own workspace, and `*` matches workspace names. Each workspace gets its own folder, named after it, in a folder called `Multiple workspaces`, and reports are pointed at their models in the other workspaces read. A report whose model is in a workspace that wasn't read shows as a live connection, with the fields it uses.

- It needs read and write permission on each item, because that is what the Fabric API asks for a definition. Items it can't read are skipped and listed in `download.skipped`, with the reason.
- It reads definitions only: no data, and nothing is written to the workspace.
- This is the only part of TrailsBI that makes network calls, and only when you call it.

## The notebook

[TrailsBI for Workspaces](https://github.com/trailsbi/trailsbi/tree/main/notebooks) is a ready-made Fabric notebook. Import it into a workspace, attach a lakehouse, and run it. It shows the Lineage page and the Scan of the workspace (or of several, listed in its `WORKSPACE` parameter), saves both to the lakehouse, keeps a copy of the definitions, and on the next run shows what changed since then with Diff. Schedule it to run every night.

In the lakehouse, `Files/TrailsBI` gets a folder named after the workspace, or `Multiple workspaces` when you list several:

```text
Files/TrailsBI/Sales/
  trailsbi reports/2026-12-24 21-00-07/    the Lineage, Scan and Diff pages of that run
  definitions/2026-12-24 21-00-07/         the definitions it read
```

Every run gets its own date and time, so it never overwrites an earlier one. Runs on several workspaces share one folder, and each is compared with the last run on the same workspaces.
