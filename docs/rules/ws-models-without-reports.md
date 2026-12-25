# Semantic models no report here uses

No report in the folders TrailsBI read uses this semantic model. It may be left over, or its reports may live elsewhere.

## What it checks

TrailsBI looks at which semantic model each report in the folder connects to, through the report's `definition.pbir`. A model that no report connects to gets a finding. The finding names the model, and the note is its path in the folder.

A report counts for a model when one of these is true:

- `byPath` points to the model's folder.
- `byConnection` has a connection string whose `initial catalog` is the model's name.
- `definition.pbir` has neither, or only a `byPath` that leads nowhere, and a model with the same folder name sits next to the report.

The rule only runs when there is something to compare: at least two reports, or at least three reports and models together. It doesn't run on an ordinary project with one report and one model. In a folder with three or more models and no reports, it lists every model.

"Here" means the folders you gave TrailsBI. It doesn't look in the Power BI service.

## Why it matters

This is information, not an error. No number is wrong and no report is broken.

If nothing uses the model, it still has a cost. An import model with a refresh schedule keeps querying its sources and using capacity. A full refresh needs about twice the model's memory, because the old copy keeps answering queries while the new one loads. People can also find an old model, build on it, and get numbers nobody maintains.

If something elsewhere uses the model, there is nothing to fix. That is common: many teams keep shared models in one workspace or repository and reports in others.

## Example

A folder has two models. `Sales Old` was replaced by `Sales`, and both reports were moved to the new one.

**Before:** `Sales Old` gets a finding.

```text
Sales Old.SemanticModel
Sales.SemanticModel
Overview.Report      uses Sales
Returns.Report       uses Sales
```

**After:** the team checked that nothing else uses `Sales Old` and removed it. The finding is gone, and the reports are the same.

```text
Sales.SemanticModel
Overview.Report      uses Sales
Returns.Report       uses Sales
```

If `Returns` should have used the other model, the fix is in `Returns.Report/definition.pbir` instead:

```json
{
  "version": "4.0",
  "datasetReference": {
    "byPath": {
      "path": "../Sales Old.SemanticModel"
    }
  }
}
```

## How to fix it

First find out whether anything uses the model. Only then decide.

### Check who uses it

1. Read the other folders too. If the reports are in another repository or workspace, give TrailsBI all the folders at once: `trailsbi lineage "D:\Models" "D:\Reports"`. If a report there uses the model, the finding goes away.
2. In the Power BI service, open the workspace that holds the model. Select the arrow next to **View**, then **Lineage**. You need the Admin, Member or Contributor role.
3. Select the impact analysis button on the model's card. The pane shows the reports and dashboards that depend on the model, in other workspaces too, with their views over the last 30 days. Items you have no access to are listed as **Limited access**.
4. Ask about uses outside reports, such as Excel workbooks and tools that connect through the XMLA endpoint. Don't take an empty impact analysis as proof that there are none. To see who has access, select **More options (...)** next to the model, then **Manage permissions**. This needs the Admin or Member role.

### If something uses it

Leave the model. If a report in this folder should use it but connects to another model, correct the path in the report's `definition.pbir`. Paths are relative and use forward slashes. The report's visuals need the same table and field names in the model you point to, so run TrailsBI again and look at [Fields missing from the semantic model](missing-fields.md).

### If nothing uses it

1. Tell the model's owner and the people with access that its data will stop updating: nobody sees a warning otherwise. Then stop the refresh. On the model's page in the service, select **Refresh** > **Schedule refresh**, turn off **Configure a refresh schedule**, and select **Apply**. The model stays available, but its data gets older. Wait long enough to cover monthly and quarterly work, and see if anyone asks.
2. Keep a copy of the model's folder, for example in Git history.
3. **Deleting a model in the service also deletes the reports and dashboard tiles built on it.** Power BI refuses with an error when a report outside the model's workspace uses it, but don't rely on that for reports in the same workspace. Check the impact analysis once more. Then, in the workspace, select **More options (...)** next to the model and **Delete**.
4. Remove the model's `.SemanticModel` folder from the project. If the workspace is connected to Git, make the change on one side and sync it, so the model isn't created again from the other.
5. Run TrailsBI again. The finding should be gone, and the reports in the Lineage view should still show their model. `trailsbi diff` between the old and new folder should show only the removed model, and the findings that went with it.

## When to leave it

- The folder holds shared models on purpose, and the reports are somewhere else.
- People use the model from Excel, paginated reports, a data agent or another tool.
- Another semantic model reads from it.
- The model is new and its reports aren't built yet.

## Good to know

- **A connection with only an ID isn't matched.** A report whose connection string is just `semanticmodelid=...`, the short form for deployment through the Fabric REST API, gives no model name. TrailsBI then can't tie it to the model in the folder, and the model gets a finding even though the report uses it. The full connection string, with `initial catalog`, is matched.
- **A renamed model isn't matched either.** With `byConnection`, the name in the connection has to equal the model's display name in its `.platform` file, or its folder name if there is none. Letter case doesn't matter.
- **A wrong path usually counts as no report.** If `byPath` leads nowhere, TrailsBI prints a warning that the model was not found. Unless a model with the report's folder name sits next to it, the report counts for no model. Fix that path before you judge the model.
- **Models that feed other models are listed.** Only reports count as a use. If a composite model in the folder reads from this one through DirectQuery, the finding stays.
- **Only `.Report` folders count.** Reports saved as `.pbix`, paginated reports and Excel files aren't read.
- **Some rules skip this model, others don't.** Its measures, columns and tables aren't listed one by one as not used in the report, and [Visible objects nothing uses](ai-unused-visible.md) skips it too. The rules about the model itself still run on it.
- **The service may have paused the refresh already.** Power BI pauses scheduled refresh after two months in which nobody opened a report or dashboard built on the model. Microsoft's description doesn't mention use through Excel, so a paused schedule isn't proof either.

## Related rules

- [Tables not used in the report](tables-not-used-in-reports.md)
- [Queries and parameters not referenced](queries-not-referenced.md)
- [Fields missing from the semantic model](missing-fields.md)

## Links

- [Semantic model impact analysis](https://learn.microsoft.com/power-bi/collaborate-share/service-dataset-impact-analysis)
- [Delete a dashboard, report, workbook, or semantic model](https://learn.microsoft.com/power-bi/create-reports/service-delete)
- [Build permission for shared semantic models](https://learn.microsoft.com/power-bi/connect-data/service-datasets-build-permissions)
- [Power BI Desktop project report folder](https://learn.microsoft.com/power-bi/developer/projects/projects-report)
