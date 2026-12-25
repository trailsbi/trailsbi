# Close to Copilot's 1,000-entity limit

Power BI's index for Copilot covers up to 1,000 tables and columns. Past that, Copilot may miss values people type.

## What it checks

TrailsBI counts the visible tables and columns of the whole model. **More than 800** gives one finding, which names the model. The warning comes early, so you have room to act before 1,000. The title is the same when you're already past it, so read the note: `827 visible tables and columns` is close, `1,240 visible tables and columns` is over.

A table counts as one, and so does each of its columns. These don't count:

- tables and columns hidden in the model, and every column of a hidden table
- tables and columns set to `Hidden` in the AI data schema (`Copilot/schema.json`), and every column of such a table
- measures and hierarchies
- the tables that **Auto date/time** makes

## Why it matters

When someone asks about "Contoso" or "Maui", Copilot has to know which column holds that value. It looks in an index that Power BI builds from the model's text columns. Microsoft gives that index two limits for large models: five million values, or 1,000 entities (tables and columns). At the limit, Copilot still answers, but from an index that doesn't have all the values. It can then miss a name that is in your data. The sign is a warning under the answer: "Copilot analyzed only part of the model due to its size".

There is a second effect. When a model's schema is too large for Copilot to work with, Copilot cuts it down before it answers. It may then say it can't see a field that is in the model. Microsoft gives no number for this.

This is only about Copilot's answers. It doesn't change your reports, their numbers, refresh or model size. If nobody asks Copilot about this model, the finding has no effect today.

## Example

A sales model still has a raw export from the CRM system, with 690 columns. The report tables were built from the same source.

| Table | Columns | Counted before | Counted after |
|---|---|---|---|
| Sales | 31 | 32 | 32 |
| Customer | 46 | 47 | 47 |
| Product | 38 | 39 | 39 |
| Date | 17 | 18 | 18 |
| CRM Export | 690 | 691 | 0 |
| **Total** | **822** | **827** | **136** |

**Before:** nothing is hidden, so the note says `827 visible tables and columns`.

**After:** `CRM Export` is left out of the AI data schema. `Copilot/schema.json` says so, shown here without its columns and measures:

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/copilot/schema/1.0.0/schema.json",
  "tables": [
    { "name": "Sales", "visibility": "Visible" },
    { "name": "Customer", "visibility": "Visible" },
    { "name": "Product", "visibility": "Visible" },
    { "name": "Date", "visibility": "Visible" },
    { "name": "CRM Export", "visibility": "Hidden" }
  ]
}
```

The table is still in the model, and visuals that use it still work.

## How to fix it

Start with the widest tables. One export or staging table often makes up most of the count.

### Leave fields out of the AI data schema

This is the safest fix, and the one Microsoft documents for the index. It doesn't change the model for reports. It does change what Copilot can answer, so keep every field that people ask about or that a verified answer uses, also as a filter.

1. In Power BI Desktop, select **Prep data for AI** on the **Home** ribbon. For a Direct Lake model, use the same button on the semantic model's page in the service.
2. Go to **Simplify data schema**.
3. Clear the tables nobody asks about. In the tables you keep, clear keys, sort columns, load dates and other technical columns.
4. Select **Apply**, and save the project.
5. Run TrailsBI again. The finding goes away at 800 or fewer.
6. Publish the model. If you deploy with Git or a deployment pipeline instead, refresh the model in the service afterwards, or Copilot doesn't get the change.
7. When the new index is ready, ask Copilot a few questions that name a value, such as a customer or a city.

### Hide them in the model too

Do this for fields that report authors don't need either. Existing visuals keep working, but verified answers don't work with hidden fields. Check those first.

1. In **Model view**, select the table or column. Hold Ctrl to select several tables.
2. In the **Properties** pane, turn on **Is hidden**.

In TMDL, add `isHidden` to the table or column:

```tmdl
table 'CRM Export'
	isHidden
```

If the model already has an AI data schema, clear the field there as well. Hidden fields are left out on their own only when the schema is first set up.

### Remove what nothing needs

This also makes the model smaller, but it **can break reports, measures and relationships**.

1. Look the column up in TrailsBI's Lineage view, which shows what uses it. Reports that TrailsBI didn't read can still use it, so check those too.
2. Take the column out in Power Query, for example with **Choose Columns**, then select **Close & Apply**.
3. Compare the two versions with `trailsbi diff` before you publish.

## When to leave it

- Nobody uses Copilot with this model.
- The count is between 801 and 1,000, people do ask about those fields, and the model isn't growing. The limit isn't reached yet. Don't leave out useful fields to clear the finding.

## Good to know

- **800 is TrailsBI's number**, not Microsoft's. Microsoft's is 1,000.
- **The count is an estimate.** Microsoft doesn't say exactly how it counts entities. Only text columns are indexed, but TrailsBI counts columns of every type.
- **Few columns can still be too much.** The limit of five million values can come first. TrailsBI doesn't check it, because the project files don't hold the data. Power BI indexes the columns with the fewest different values first, and skips a column that would cross the limit. Text values of 100 characters or more aren't indexed either.
- **A field hidden in the model never counts here**, even if you selected it in the AI data schema. The real number can then be higher than the note.
- **A damaged `schema.json` hides nothing for TrailsBI.** The count goes up until the file is valid again.
- **To see if Copilot cut the schema down**, use **Download diagnostics** in the **...** menu of the Copilot pane in Desktop. Look for `AgentSchemaReduced` in the warnings.
- **The index needs Q&A.** Power BI indexes only models that have the Q&A setting on.

## Related rules

- [No AI data schema](ai-no-schema.md)
- [Visible objects nothing uses](ai-unused-visible.md)
- [Visible key and ID columns](ai-visible-keys.md)
- [Q&A is off, so Copilot can't index values](ai-qna-disabled.md)

## Links

- [Frequently asked questions about preparing data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Prepare your data for AI: AI data schemas](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-data-schema)
- [Prepare your data for AI](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai)
- [Understanding the "Copilot analyzed only part of the model due to its size" warning](https://blog.crossjoin.co.uk/2025/10/26/understanding-the-copilot-analyzed-only-part-of-the-model-due-to-its-size-warning-in-power-bi-copilot/)
