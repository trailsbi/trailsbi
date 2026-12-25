# Fields missing from the semantic model

A report or a DAX formula names something the semantic model doesn't have, so visuals and calculations that use it can show an error.

## What it checks

TrailsBI takes every column, measure and hierarchy level that the report names and looks for it in the semantic model. It does the same with what the model's own DAX names. It reads:

- the fields, sort order, filters and formatting of each visual
- page filters, report filters, page formatting, and drillthrough and tooltip fields
- the DAX of measures defined in the report, including whole tables, as in `COUNTROWS(Sales)`
- the model's DAX: measures, calculated columns and tables, calculation items, row-level security filters
- a few model properties that name a field, such as the base column of an aggregation

A visual or filter stores the table of each field, and the field has to be in that table. So these are findings too:

- a measure that moved to another table, or whose table was renamed
- a column that is now a measure, or the other way round
- a hierarchy that was deleted, shown as `Hierarchy.Level`
- the automatic date hierarchy of a column that no longer has one, usually because **Auto date/time** was turned off, shown as `OrderDate.Date Hierarchy`

DAX finds a measure by its name alone, so a formula that names a moved measure isn't a finding, unless the table it names is gone.

A finding names what wasn't found and the table it was expected in. The table is empty for a missing table, and for a measure that the model's DAX names without one. The note, such as `2 use(s)`, counts the different visuals, pages, measures and other objects that name it. Report filters count as one. A visual that uses the field twice counts once.

If a whole table was renamed or removed, each of its columns and measures that a visual uses is a finding of its own.

The check needs the semantic model's files. When the report connects to a published model that isn't in the folder, nothing is reported.

## Why it matters

This is an error, and readers of the report see it. A visual whose field is gone usually shows a grey box with "Something's wrong with one or more fields" in place of the chart. If the missing field is only used in formatting, such as a measure that sets a color, the effect can be smaller. A model measure with a missing name in its DAX gives an error in every visual that uses it.

The usual causes:

- A field or table was renamed or deleted in the model while the report wasn't open with it. Power BI Desktop updates the visuals in the same file when you rename a field, but not other reports that connect to the model.
- The model was edited outside Desktop, in TMDL files or another tool. The report's files don't follow.
- Two branches were merged: one renamed a field, the other added a visual with the old name.
- The report was pointed at another model, or another version of it.
- A measure was moved to another table, or **Auto date/time** was turned off while visuals still used the date hierarchy.

## Example

The measure `Total Sales` was renamed to `Net Sales` in the model's files:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Amount])
		formatString: #,0
```

Before: a card in the report still asks for the old name. This is the part of its `visual.json` that matters. The finding is `Total Sales` in `Sales`.

```json
{
  "field": {
    "Measure": {
      "Expression": { "SourceRef": { "Entity": "Sales" } },
      "Property": "Total Sales"
    }
  },
  "queryRef": "Sales.Total Sales"
}
```

After: the card asks for the name that exists, and the finding is gone.

```json
{
  "field": {
    "Measure": {
      "Expression": { "SourceRef": { "Entity": "Sales" } },
      "Property": "Net Sales"
    }
  },
  "queryRef": "Sales.Net Sales"
}
```

## How to fix it

First find out what happened to the field. Select the finding in TrailsBI's Lineage view to see what uses it. If a measure with the same name is in another table, the details say which: **Measure with this name**. If you have an older version of the project, `trailsbi diff old new` says whether the field was renamed, moved or deleted, and what that broke.

Then choose one of these.

### The change was a mistake, or many reports use the old name

Put the old name back in the model: rename the field, or restore the deleted one from an earlier version. This repairs every report at once, including those TrailsBI can't see. Rename it in Power BI Desktop, which updates the model's own DAX too. If you edit the TMDL files, change the formulas that use the name yourself. If other reports were already changed to the new name, they break when you do this, so check them first.

### The field has a new name, and few visuals use it

1. Open the report in Power BI Desktop and select the visual.
2. In the **Visualizations** pane, find the field with a warning sign. Look in the **Filters** pane too.
3. Drag the right field from the **Data** pane to the same place, then remove the broken one.
4. Check the visual's sort order and formatting. Settings made for the old field, such as its display name, number format or conditional formatting, may have to be made again.

Be careful with the **Fix this** button on the visual. It removes the broken field and doesn't look for its new name.

### The field has a new name, and many visuals use it

Edit the report's files. This keeps the formatting. The project has to be saved as a Power BI project (PBIP) with the report in the PBIR format, which has a `definition` folder. Microsoft doesn't support editing the older format, a single `report.json`. Current versions of Desktop convert it to PBIR when you edit and save the report.

1. Save the project in Desktop and commit it or make a copy, so you can go back.
2. Open the project's folder in an editor such as Visual Studio Code. Search the `.Report` folder for the old name.
3. Replace the name in `Property`. If the table was renamed or the field moved, replace the table in `Entity` too. Another table can have a field with the same name, so check the table at each place. In filters the table can be a short alias, defined in the filter's `From` list.
4. Replace the old `Table.Field` text, such as `Sales.Total Sales`, wherever it appears: in `queryRef` and in the `metadata` of formatting selectors. If only one of them changes, formatting can lose its field. Leave `nativeQueryRef` as it is if the visual has visual calculations, because they refer to the field by that name.
5. Include the `bookmarks` folder, mobile layouts (`mobile.json`) and the DAX in `reportExtensions.json`.
6. Save the files. In Desktop, select **Apply external changes** in the banner. It discards anything you changed in Desktop and didn't save. This needs the August 2026 release or later. In older versions, close the project before you edit and open it again after.

### A formula in the model names it

Open the measure, column, table or role that the Lineage view shows, and correct the name in its DAX. If what it names is gone for good, rewrite the formula without it, or delete the object if nothing uses it.

### The automatic date hierarchy is gone

Replace it in the visual with fields from your date table, such as year and month. In DAX, replace `Sales[OrderDate].[Year]` with a column of the date table, or with `YEAR` of the date. To get the old hierarchy back instead, turn on **Auto date/time** for the file: **File** > **Options and settings** > **Options** > **Current File** > **Data Load**. That adds a hidden date table for each imported date column that isn't already on the many side of a relationship.

### The field is gone for good

Remove it from the visuals, filters and report measures that name it, or delete visuals that have no purpose without it. If the numbers are still needed, create the measure or column again in the model.

### Check the result

Run `trailsbi lineage` again: the finding should be gone. `trailsbi diff old new` lists the repaired visuals under "Fixed by this change". Then open each page in Desktop, and try the bookmarks.

To stop this from happening again, add `trailsbi diff old new --fail-on new-broken` to your build. It fails when a change breaks a reference.

## When to leave it

Rarely. Two cases can wait:

- The model in the folder is older or newer than the one the report really uses. Get the matching version and run TrailsBI again before you change anything.
- The field is only used on a hidden page or a hidden visual that nobody needs. Deleting that page or visual is still better, because the next person can't tell the error is harmless.

## Good to know

- **Upper and lower case don't matter** when names are compared.
- **Unclear names in DAX aren't reported.** `[Category]` without a table isn't a finding if any table has a column with that name. Nor is a name the formula may make itself, such as `[Value]` or a column added with `SELECTCOLUMNS`.
- **DAX user-defined functions are checked when something calls them.** The missing name then counts as used by what calls the function. In a function with parameters, a missing name without a table isn't reported, because a table it's given can have any column.
- **Relationships, hierarchy levels and sort columns aren't checked.** If one of them names a deleted column in the TMDL files, this rule says nothing.
- **Bookmarks and mobile layouts aren't checked.** Search their files yourself after a rename.
- **Leftover formatting is ignored on purpose.** A formatting selector that points at an old field isn't reported.
- **Other reports aren't seen.** TrailsBI checks the reports in the folder you give it. Before you rename a field in a shared model, include every report you can.

## Related rules

- [AI instructions refer to fields that don't exist](ai-instructions-unknown-fields.md)
- [Keep measures in the model](report-measures-in-model.md)
- [Measures not used in the report](measures-not-used-in-reports.md)
- [Columns not used in the report](columns-not-used-in-reports.md)

## Links

- [Edit PBIP files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
- [Power BI Desktop project report folder](https://learn.microsoft.com/power-bi/developer/projects/projects-report)
- [Fix Power BI "Something is wrong with one or more fields"](https://data-goblins.com/something-is-wrong-with-one-or-more-fields)
- [Auto date/time in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-auto-date-time)
