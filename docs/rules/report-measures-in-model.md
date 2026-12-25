# Keep measures in the model

This measure is defined in one report, not in the semantic model. Nothing else can use it, and copies in other reports can drift apart.

## What it checks

A report that connects live to a published semantic model can have measures of its own, called report measures or report-level measures. This rule lists every one, hidden or not, whether or not a visual uses it.

TrailsBI finds them in the report's files: `definition/reportExtensions.json` in the current format (PBIR), or inside `report.json` in the older one. The semantic model doesn't have to be in the folder.

Each finding names the measure and the table it's shown under. The note, such as `in report Regional Sales`, says which report holds it.

## Why it matters

The report works, and its numbers can be right. This is about maintenance and reuse:

- **Nobody else can use it.** Other reports, Excel, Copilot and data agents work from the semantic model, so they can't find the measure.
- **It gets copied.** The next report that needs the number gets its own version. When the definition of a margin changes, someone has to find every copy. A missed one shows a different number under the same name.
- **It's easy to overlook.** Someone who opens only the model doesn't see it. They can rename a column without knowing that a report's formula depends on it.

Start with measures that several reports define, and with numbers people make decisions on. A small helper for one chart can wait.

## Example

The report Regional Sales has its own measure, `Average Order Line`, and a card shows it.

Before, in the report's `reportExtensions.json`:

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/reportExtension/1.0.0/schema.json",
  "name": "extension",
  "entities": [
    {
      "name": "Sales",
      "measures": [
        {
          "name": "Average Order Line",
          "dataType": "Decimal",
          "expression": "AVERAGE(Sales[Amount])",
          "formatString": "#,0.00"
        }
      ]
    }
  ]
}
```

The card's `visual.json` asks for the report's measure, which is what `"Schema": "extension"` means:

```json
{
  "Measure": {
    "Expression": {
      "SourceRef": {
        "Schema": "extension",
        "Entity": "Sales"
      }
    },
    "Property": "Average Order Line"
  }
}
```

After, the measure is in the model, in `Sales.tmdl`:

```tmdl
table Sales

	/// Average amount of one order line, before returns.
	measure 'Average Order Line' = AVERAGE(Sales[Amount])
		formatString: #,0.00
```

The report no longer has `reportExtensions.json`, and the card asks for the model's measure:

```json
{
  "Measure": {
    "Expression": {
      "SourceRef": {
        "Entity": "Sales"
      }
    },
    "Property": "Average Order Line"
  }
}
```

The formula is the same. Now every report on the model can use it.

## How to fix it

**Copying the formula into the model isn't enough.** The visuals still ask for the report's measure. If you add a model measure with the same name, or delete the report measure first, they can break until you change them too.

### Decide what to move

1. Select the measure in TrailsBI's Lineage view. It shows the DAX, the report, and the visuals that use it. TrailsBI doesn't read what bookmarks use, so check those in the report. If nothing uses the measure, delete it and stop here.
2. Check whether the model already has a measure that gives the same number. If so, don't add another: point the visuals at that one.
3. Look for other report measures in its formula. Move those too, because a model measure can't use a report measure.

You need write permission on the semantic model. If it isn't yours, send its owner the formula, format and description.

### One or a few visuals: in Power BI Desktop

Use a new name for the model measure here, such as `Avg Order Line`. Names have to be unique across the model and the report, and with a new name the report keeps working while you change it.

1. Open the semantic model in Power BI Desktop. Select the table, then **New measure**, and paste the formula. Set the same format, display folder and data category, and add a description.
2. Publish the model.
3. Reopen the report. In each visual, replace the report measure with the model's. Check filters, sorting, tooltips, conditional formatting and bookmarks too.
4. Compare the numbers, then delete the report measure.
5. Publish the report.

### Many visuals, or to keep the name: in the files

This needs the report saved as a Power BI project in the PBIR format. Keep a copy of the project, or commit it first. If the published report is in use, pick a quiet moment: its visuals can show errors between steps 4 and 6.

1. Note a few numbers from the visuals, to compare later. Save the report and close it in Desktop. In its `definition` folder, search all files, bookmarks included, for `"Schema": "extension"`. If you're moving every report measure, remove it everywhere. If some stay, remove it only where the `Property` below it is a measure you're moving.
2. Look at the filters too. There the `Schema` can be in a `From` list, and the measure's name further down, under `Where`. Remove it from the list unless a report measure that stays uses the same entry. The files must still be valid JSON, so check the commas.
3. Remove the measure from `reportExtensions.json`. If none are left, delete the file. If some stay and their `references` list the moved measure, remove `"schema": "extension"` there too.
4. Add the measure to the model with exactly the same name, in the same table: with **New measure**, or in the table's `.tmdl` file. For several at once, open the model, paste them into **DAX query view** as `DEFINE MEASURE` lines and select **Update model with changes**. That adds the formulas, and descriptions written as `///` lines above them. Set the formats afterwards. Publish the model.
5. Open the report again. Look at every page and bookmark, and compare the numbers with the ones you noted.
6. Publish the report.

### Check the result

Run TrailsBI again: the finding should be gone, with no new [Fields missing from the semantic model](missing-fields.md). `trailsbi diff` against the earlier version shows the measure as removed from the report and added to the model. It says the visuals may show different numbers, because it doesn't calculate them. Compare the numbers yourself.

## When to leave it

- The measure only makes sense in this report, such as a chart title, a color or a label.
- You're trying out an idea. Move it once others rely on it.
- You can't change the model, and its owner won't add the measure. Keep the name clearly different from the model's measures.

## Good to know

- **A leftover reference isn't reported.** If the measure is in the model but a visual still says `"Schema": "extension"`, TrailsBI treats the visual as using the model's measure. Search the files for that text and open the report to be sure.
- **Older report format.** Microsoft doesn't support editing `report.json` by hand. A current Desktop converts the report to PBIR when you edit and save it.
- **A project that opens its model too.** When `definition.pbir` points at a local model, Desktop opens that model for editing, and **New measure** adds to the model. To work with the report's own measures, Microsoft suggests a second `.pbir` file that connects to the published model.
- **Dynamic format strings** only work on model measures, one more reason to move a measure that needs one.
- **The same measure can have other findings**: [Measures defined only in reports](ai-report-measures.md), which looks at it for Copilot, and [Measures not used in the report](measures-not-used-in-reports.md).
- Visual calculations aren't report measures, and this rule doesn't list them.

## Related rules

- [The same report measure in several reports](ws-repeated-report-measures.md)
- [Measures defined only in reports](ai-report-measures.md)
- [Measures not used in the report](measures-not-used-in-reports.md)
- [Fields missing from the semantic model](missing-fields.md)

## Links

- [Measures in Power BI Desktop: report-level measures](https://learn.microsoft.com/power-bi/transform-model/desktop-measures)
- [DAX query view: report measures and updating the model](https://learn.microsoft.com/power-bi/transform-model/dax-query-view)
- [Power BI Desktop project report folder](https://learn.microsoft.com/power-bi/developer/projects/projects-report)
- [New ways to move report-level measures into a semantic model (Brunner BI)](https://www.brunner.bi/post/new-ways-to-move-report-level-measures-into-a-semantic-model-in-power-bi-1)
