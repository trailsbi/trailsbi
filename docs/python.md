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

| Function | Writes | Options |
|---|---|---|
| `trailsbi.where_used(project, name)` | Nothing: it returns a measure, column, table or query's DAX or Power Query, properties, and where it is used and comes from, as text (`str()`) and as `found` | `name` as `Total Sales` or `Sales[Total Sales]` |
| `trailsbi.lineage(*projects)` | The Lineage page | `output`, `model`, `report`, `workspace`, `with_reports`, `split`, `save` (off by default: no run is saved) |
| `trailsbi.scan(*projects)` | The Scan page and its [JSON](scan.md#the-json) | `output`, `model`, `report`, `workspace` |
| `trailsbi.diff(old, new)` | The Diff page, Markdown and [JSON](diff-json.md) | `output`, `fail_on`: one condition or a list, as for [`--fail-on`](build-servers.md#fail-the-build-when-something-breaks) |

When the command can't do its work, such as a folder that isn't there, it raises `trailsbi.TrailsBIError`, whose `result` holds what it printed. Pass `check=False` to get the result back instead. A `--fail-on` condition that was met doesn't raise: `failed_on` is true and the files are written.

## In a notebook

`page.show()` shows the page in the notebook: with `displayHTML` in Fabric and Synapse, and as an output in Jupyter and VS Code. The page sits in a frame of its own, so it doesn't mix with the notebook.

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

In a Fabric notebook it signs in as you. Elsewhere, give it a token for `https://api.fabric.microsoft.com`, or a function that returns one: `fabric.download("Sales", token=...)`. `models=` and `reports=` read only the items named, with `*` wildcards.

### Several workspaces

Reports and the models they use are often in different workspaces. Give a list, and Lineage follows each field from the model in one workspace to the reports in the others:

```python
folder = fabric.download(["", "Shared models", "Finance*"])  # this one, another, and all named Finance…
trailsbi.lineage(folder).show()
```

`""` is the notebook's own workspace, and `*` matches workspace names. Each workspace gets its own folder, named after it, and reports are pointed at their models in the other workspaces read. A report whose model is in a workspace that wasn't read shows as a live connection, with the fields it uses.

- It needs read and write permission on each item, because that is what the Fabric API asks for a definition. Items it can't read are skipped and listed in `download.skipped`, with the reason.
- It reads definitions only: no data, and nothing is written to the workspace.
- This is the only part of TrailsBI that makes network calls, and only when you call it.

## The notebook

[TrailsBI for Workspaces](https://github.com/trailsbi/trailsbi/tree/main/notebooks) is a ready-made Fabric notebook. Import it into a workspace, attach a lakehouse, and run it. It shows the Lineage page and the Scan of the workspace (or of several, listed in its `WORKSPACE` parameter), saves both to the lakehouse's `Files/TrailsBI`, keeps a copy of the definitions, and on the next run shows what changed since then with Diff. Schedule it to run every night.
