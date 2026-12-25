# Perspectives with no objects

A perspective has no fields in it, so anyone who picks it gets an empty field list. Fill it or delete it.

## What it checks

A perspective is a named subset of the model's tables, columns, measures and hierarchies. The rule reports every perspective that holds nothing, which is one of these:

- It has no tables: no `perspectiveTable` under it in TMDL.
- It has tables, but none of them lists a column, measure or hierarchy, and none has `includeAll`.

Each finding names one perspective. There is no note.

## Why it matters

An empty perspective doesn't change numbers, speed, model size or refresh. For most models this is housekeeping.

It matters if someone uses it. Perspectives show up in two places:

- **Personalize visuals** in Power BI reports. The report's author can choose a perspective for a page, and readers then pick from its fields only. An empty one leaves no fields to offer.
- Client tools such as Excel, where a user can connect to a perspective and not the whole model. With an empty one, the field list is empty too.

It can also be a sign of unfinished work: someone created the perspective and never added the fields, or removed them all.

## Example

**Before:** `Finance` has a name and nothing else.

```tmdl
perspective Finance
```

**After:** it holds one measure from `Sales` and everything in `Date`.

```tmdl
perspective Finance

	perspectiveTable Sales

		perspectiveMeasure 'Net Sales'

	perspectiveTable Date
		includeAll
```

A `Finance` that lists `perspectiveTable Sales` with nothing under it is reported too: naming a table doesn't add its fields.

If nobody needs `Finance`, the "after" is a model without it.

## How to fix it

First find out whether anyone uses it:

1. In Power BI Desktop, open each report that uses the model, including reports kept outside this project. Select an empty area of a page, open the **Format** pane, and look at **Report-reader perspective** under **Personalize visual**. Do this for each page. The section is there only when **Personalize visuals** is on for the report.
2. In a project saved with the PBIR format, it's quicker to search the `.Report` folder for `perspectiveRef`, the setting that holds a page's perspective.
3. Ask whether anyone connects to the perspective by name from Excel or another tool. The project's files can't tell you.

Then fill it or delete it.

### Fill it

1. In Power BI Desktop, open **TMDL view** and start a new, empty tab. Desktop has no dialog for editing perspectives.
2. Write the script with your own names. Use `perspectiveColumn`, `perspectiveMeasure` and `perspectiveHierarchy` for single fields, or `includeAll` for a whole table:

   ```tmdl
   createOrReplace

   	perspective Finance

   		perspectiveTable Sales

   			perspectiveMeasure 'Net Sales'

   		perspectiveTable Date
   			includeAll
   ```

3. Select **Preview** to see what changes, then **Apply**, and save.
4. If a report page should use the perspective, choose it there under **Report-reader perspective**.

The script replaces the whole perspective, so list everything that belongs in it.

### Delete it

If a page still uses the perspective, first set **Report-reader perspective** on that page to another one or to **Default fields**. Microsoft advises this check before you delete any perspective.

You do this in the files of a Power BI project (PBIP). If you have a `.pbix`, save it as a project first.

1. Save the project in Power BI Desktop.
2. In the `.SemanticModel` folder, delete the perspective's file in `definition/perspectives`, for example `Finance.tmdl`.
3. In `definition/model.tmdl`, delete its `ref perspective` line if there is one.
4. In Desktop, select **Apply external changes** in the banner that appears (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

If the model is saved as `model.bim`, remove the perspective's entry from the `perspectives` list in that file.

### Check the result

Run TrailsBI again: the finding should be gone. `trailsbi diff` against the earlier version should show the perspective as changed or removed, and no change to tables, columns or measures. If a page uses the perspective, open the report, personalize a visual on that page, and check the fields on offer.

## When to leave it

- You are about to fill it. The finding is a reminder until then.
- Something outside your project, such as an Excel workbook, connects to the perspective by name, and you can't change that yet. Filling it is better than keeping it empty.

## Good to know

- **One field is enough to pass.** If one table has a field or `includeAll`, the rule is satisfied, even when the perspective's other tables are empty. It also doesn't check whether the fields listed are the right ones.
- **A perspective isn't security.** Leaving a field out only takes it off the list. Use row-level or object-level security to protect data.
- **Deleting a perspective doesn't delete fields.** The tables, columns and measures stay in the model.
- **A TMDL view script can't delete a perspective.** The documented command, `createOrReplace`, creates or replaces objects, which is why the steps above delete the file.

## Related rules

- [Calculation groups with no calculation items](calculation-groups-with-no-calculation-items.md)

## Links

- [Let users personalize visuals in a report](https://learn.microsoft.com/power-bi/create-reports/power-bi-personalize-visuals)
- [Perspectives in Analysis Services tabular models](https://learn.microsoft.com/analysis-services/tabular-models/perspectives-ssas-tabular)
- [Use TMDL view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Edit PBIP files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
