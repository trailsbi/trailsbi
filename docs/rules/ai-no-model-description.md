# Model has no description

The semantic model has no description of its own, so a person or AI tool that opens it isn't told what it covers or which conventions its numbers follow.

## What it checks

Each semantic model is checked once. You get the finding when the model object itself has no description, or one that is only spaces. In a Power BI project, that is the `///` text directly above `model Model` in `definition/model.tmdl`. In a `model.bim` file, it's the model's `description`.

The finding names the semantic model. There is no note. The rule only asks whether a description exists, not whether it's any good.

## Why it matters

This is a small gap. Numbers, speed, refresh and reports are the same with or without the description. The finding is information only and doesn't lower the AI readiness score.

The description helps whoever reads the model's definition: a colleague who takes it over, or an AI tool that works on the project's files. It can say in three lines what table and field names can't: what the model covers, what it leaves out, and which conventions apply everywhere. Tools that can query the model can also read it with the DAX function `INFO.MODEL`, if they have enough permission on the model.

Don't expect better answers from Copilot in Power BI. Microsoft [says](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq) Copilot uses descriptions only for DAX queries and search, and its list of what search reads inside a semantic model has the descriptions of tables, columns and measures, not the model's. Search in the standalone Copilot, which Microsoft is retiring, also reads the item's description, but that is a different text: see [For people in the Power BI service](#for-people-in-the-power-bi-service). If you have an hour for AI readiness, spend it on the AI data schema, verified answers and AI instructions first.

## Example

**Before:** `definition/model.tmdl` starts with the model and says nothing about it.

```tmdl
model Model
	culture: en-US
	defaultPowerBIDataSourceVersion: powerBI_V3

ref table Sales
ref table Store
ref table Date
```

**After:** three lines above `model Model` give the scope, the conventions and where to go for something else.

```tmdl
/// Net sales from the web shop and the stores, one row per order line, from January 2027.
/// Refreshed daily at 06:00. Amounts are in euros, without VAT.
/// For budgets, use the Finance Plan model.
model Model
	culture: en-US
	defaultPowerBIDataSourceVersion: powerBI_V3

ref table Sales
ref table Store
ref table Date
```

Only the description is new.

## How to fix it

Adding a description can't break a report. Write two or three sentences first:

- what the model covers, and from when
- how fresh the data is
- conventions that apply everywhere, such as currency, VAT or the fiscal year
- what it doesn't cover, and which model does

Leave out passwords, server names and anything else that not every reader of the model should see.

### In the project's files

This is the shortest way if you save as a Power BI project (PBIP).

1. Save your work in Power BI Desktop. Loading the edit discards anything that isn't saved.
2. Open `definition/model.tmdl` in the `.SemanticModel` folder with a text editor.
3. Put one or more lines that start with `///` directly above `model Model`. Don't indent them, and leave no blank line in between.
4. Save the file, then select **Apply external changes** in the banner in Desktop (August 2026 release or later). In an older release, close and reopen the project.
5. Run TrailsBI again. `trailsbi diff` against the earlier version should show only the model's description as changed.

If the project has a `model.bim` file instead of a `definition` folder, add `"description": "..."` inside the `model` object, next to `culture`.

### In TMDL view

Use this for a `.pbix` file. The script holds the whole model, so change nothing else in it.

1. In Power BI Desktop, open **TMDL view** and script the entire semantic model to a new tab.
2. Find the line `model Model` and add the `///` lines directly above it, with the same indentation as that line.
3. Select **Preview** and check that the description is the only difference.
4. Select **Apply**, then save.

### For people in the Power BI service

The service has a description too. It's what people see in the tooltip in the semantic models hub and on the model's details page, so it does more to help them find the right model. Open the semantic model's settings, fill in **Semantic model description**, and select **Apply**. This alone doesn't clear the finding.

## When to leave it

- The model has one author and one report, and nobody else opens it.
- It's a prototype whose scope still changes every week.
- The scope and conventions are already written where your team looks, and no tool reads the model's files.

## Good to know

- **TrailsBI doesn't read the service's description.** In a project under Git, that text can be in the `.platform` file. TrailsBI doesn't count it here. We found nothing from Microsoft that says the two are kept in step, so fill in both if you need both.
- **It isn't AI instructions.** Rules that Copilot should follow, such as "sales means net sales", belong in **Prep data for AI**, under **Add AI instructions**.
- **A Fabric data agent has its own description** for each data source, set in the agent (in preview for semantic models). It helps the agent choose between sources.
- **Only `///` counts.** A `//` line isn't a description, and neither is a `///` line with no text.
- **A blank line after `///` isn't valid TMDL.** TrailsBI accepts it and reports nothing, but Power BI doesn't allow it.
- **The length isn't checked.** The rule on descriptions longer than 200 characters looks at tables, columns and measures only. Still, put the scope first.

## Related rules

- [No AI instructions](ai-no-instructions.md)
- [Visible tables with no description](ai-table-no-description.md)
- [Visible measures with no description](ai-measure-no-description.md)
- [Visible objects with no description](objects-with-no-description.md)

## Links

- [Tabular Model Definition Language (TMDL)](https://learn.microsoft.com/analysis-services/tmdl/tmdl-overview)
- [Add semantic model descriptions in Power BI](https://learn.microsoft.com/power-bi/connect-data/service-dataset-description)
- [Find content using Power BI Copilot search](https://learn.microsoft.com/power-bi/create-reports/copilot-search-new-content)
- [INFO.MODEL function (DAX)](https://learn.microsoft.com/dax/info-model-function-dax)
