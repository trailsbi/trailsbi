# Python

`import trailsbi` runs Lineage, Scan and Diff from Python. Scripts and notebooks use it.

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
| `trailsbi.lineage(*projects)` | The Lineage page | `output`, `model`, `report`, `workspace`, `with_reports`, `split`, `save` (off by default: no run is saved) |
| `trailsbi.scan(*projects)` | The Scan page and its [JSON](scan.md#the-json) | `output`, `model`, `report`, `workspace` |
| `trailsbi.diff(old, new)` | The Diff page, Markdown and [JSON](diff-json.md) | `output`, `fail_on`: one condition or a list, as for [`--fail-on`](build-servers.md#fail-the-build-when-something-breaks) |

When the command can't do its work, such as a folder that isn't there, it raises `trailsbi.TrailsBIError`, whose `result` holds what it printed. Pass `check=False` to get the result back instead. A `--fail-on` condition that was met doesn't raise: `failed_on` is true and the files are written.

## In a notebook

`page.show()` shows the page in the notebook: with `displayHTML` in Fabric and Synapse, and as an output in Jupyter and VS Code. The page sits in a frame of its own, so it doesn't mix with the notebook.
