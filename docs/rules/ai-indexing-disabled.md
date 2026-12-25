# Copilot indexing is turned off

The model's own setting turns Copilot's index off, so Copilot can miss the product, city or customer names people type.

## What it checks

TrailsBI reads `Copilot/settings.json` in the `.SemanticModel` folder. The finding appears when `indexingEnabled` is `false`. There is one finding per semantic model. It names the model, and the note says **indexingEnabled is false**.

The rule doesn't run for a model when TrailsBI can't tell whether indexing is on:

- the project has no `Copilot/settings.json`
- the file doesn't have `indexingEnabled`, or its value is `null` or text such as `"false"`
- the file isn't valid JSON, in which case TrailsBI also prints a warning

## Why it matters

Someone asks "What did we sell of Trail Runner 2 in March 2027?" Trail Runner 2 isn't a table, column or measure. It's a value in a text column. Copilot uses an index of the model's text values to find which column holds it.

Without that index, Copilot has only names, descriptions and instructions to go on. It may filter the wrong column or not find the value. Questions that name only measures and columns, such as "total sales by month", depend on it much less.

Reports, measures and refresh results don't change. If nobody asks AI questions about this model, the finding has no effect today.

## Example

A `Product` table has a text column whose values people type in questions:

```tmdl
table Product

	column 'Product Name'
		dataType: string
		sourceColumn: ProductName
```

The TMDL is the same before and after. Only `Copilot/settings.json` differs.

**Before:** indexing is off.

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/copilot/settings/1.0.0/schema.json",
  "indexingEnabled": false
}
```

**After:** indexing is on, so Copilot can match "Trail Runner 2" to `Product Name`.

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/copilot/settings/1.0.0/schema.json",
  "indexingEnabled": true
}
```

## How to fix it

This doesn't change tables, measures or visuals, so it can't break a report. It does let Power BI store an index of text values, and on a DirectQuery model, building it sends queries to your source. If someone turned indexing off on purpose, find out why first. "When to leave it" has the likely reasons.

In Power BI Desktop:

1. Select **Prep data for AI** on the **Home** ribbon. If the tabs are disabled, Q&A is off for the model: select **Turn on Q&A**.
2. Look for a **Copilot indexing** setting in the dialog. You may not have it: people have reported it missing, and Microsoft's current guide to the dialog doesn't describe it. In that case, edit the file as described below.
3. Turn indexing on, close the dialog, and save the project.

In a text editor:

1. Save and close the project in Desktop, so that Desktop doesn't write over your edit.
2. Open `Copilot/settings.json` in the `.SemanticModel` folder and set `indexingEnabled` to `true`, without quotes. Leave the other lines as they are.
3. Open the project again and save it. Check that the file still says `true`.

Then, whichever way you used:

1. Check that Q&A is on too. In Desktop it's under **File** > **Options and settings** > **Options** > **Current File** > **Data Load**. Microsoft's documentation says Power BI indexes models that have Q&A on, so don't rely on this setting alone.
2. Run TrailsBI again. The finding goes away once `indexingEnabled` is `true`. `trailsbi diff` against the earlier version lists it as fixed under Health, and **Prep data for AI** as changed on the semantic model. If you changed nothing else, no measure, column or visual is listed.
3. Publish. If you deploy through Git or a deployment pipeline instead, refresh the model in the service afterwards so that the change is picked up. For DirectQuery and Direct Lake models, that works only once a day.
4. Ask Copilot a question with a value from a text column, and check the filter it used. The first index can take an extra 15 minutes. Until it's ready, Copilot may say that it's syncing with the data model.

## When to leave it

- Nobody uses Copilot with this model.
- The text values shouldn't be copied into an index, for example names of patients. If that's true of only some columns, you can turn indexing on and leave those columns out of the AI data schema: Power BI doesn't index them.
- It's a DirectQuery model on a source that can't take the extra queries, or on one that doesn't support approximate distinct counts. In the second case Power BI doesn't index the columns anyway.

## Good to know

- **There are two settings.** This one is in `Copilot/settings.json`. Q&A is `qnaEnabled` in `definition.pbism`, and [another rule](ai-qna-disabled.md) checks it. You can have either finding without the other.
- **Microsoft documents this one thinly.** The file's published format lists `indexingEnabled` as true, false or null, and doesn't explain null or how the setting works together with Q&A.
- **No finding doesn't mean indexing is on.** Without the file, TrailsBI can't tell.
- **On doesn't mean everything is indexed.** Only text columns are. Values of 100 characters or more are skipped, and the index stops at 5 million values or 1,000 tables and columns. Columns you hide in the AI data schema aren't indexed.
- **The service may differ from the file.** TrailsBI reads your project, not the published model.

## Related rules

- [Q&A is off, so Copilot can't index values](ai-qna-disabled.md)
- [No AI data schema](ai-no-schema.md)
- [Close to Copilot's 1,000-entity limit](ai-entity-limit.md)

## Links

- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Prepare your data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai)
- [Data sources for natural language Q&A](https://learn.microsoft.com/power-bi/natural-language/q-and-a-data-sources)
- [The format of Copilot/settings.json](https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/copilot/settings/1.0.0/schema.json)
