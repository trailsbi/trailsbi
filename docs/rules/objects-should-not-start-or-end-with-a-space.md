# Objects should not start or end with a space

A name in the model has a space before or after it. You can't see it, but formulas and tools that use the name have to match it.

## What it checks

The names of tables, columns, measures, hierarchies, partitions and perspectives. A name is reported if its first or last character is a space, a tab, a line break or a non-breaking space. Hidden objects count too.

The finding gives the kind of object, its name, and its table if it has one. It has no note, and the extra space is hard to see in the finding, so the name can look correct. Check both ends.

Spaces inside a name, as in `Net Sales`, are fine and never reported.

## Why it matters

Mostly for the people who work on the model. It doesn't change your numbers or slow anything down. TrailsBI lists the finding as an error, but it's a naming problem, not a sign of wrong results.

- **Formulas**: inside the brackets, the space is part of the name: `[Net Sales ]`. It's easy to miss when you write or review DAX.
- **Lookalikes**: someone who doesn't notice the space can add a second `Net Sales` next to `Net Sales `. In a list, the two look the same.
- **Tools**: Microsoft's naming rules for tabular tables and columns exclude leading and trailing spaces. DAX accepts them only inside brackets or quotes. A script or tool that trims names won't find the object.

These spaces usually come from a column header in a file, a pasted name, or a deleted word such as "copy" at the end of a duplicated object's name.

## Example

A column header in the source ends with a space, and so does a measure's name.

Before:

```tmdl
table Sales

	measure 'Net Sales ' = SUM(Sales[Net Amount ])

	measure 'Average Sale' = DIVIDE([Net Sales ], COUNTROWS(Sales))

	column 'Net Amount '
		dataType: decimal
		summarizeBy: sum
		sourceColumn: "Net Amount "
```

After:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	measure 'Average Sale' = DIVIDE([Net Sales], COUNTROWS(Sales))

	column 'Net Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: "Net Amount "
```

The column, the measure and both formulas have the name without the space. `sourceColumn` keeps it, because it has to match the column that the query returns. The rule doesn't check it.

## How to fix it

**This is a rename, so it can break reports.** Reports in other files that use this model keep looking for the old name. Before you start, open TrailsBI's Lineage view to see what uses the object, and list the other reports connected to the model. Also check that the name without the space isn't already taken. If it is, compare the two objects, then give one a different name or move its users to the other.

### In Power BI Desktop

This works for tables, columns, measures and hierarchies.

1. In the **Data** pane, right-click the object and select **Rename**.
2. Delete the whole name, type it again without the space, and press Enter.
3. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report. For an imported column, it may also add a rename step to the query.
4. Publish, then open the other reports connected to the model and replace the field where a visual is broken.

### In the TMDL files

Use this for partitions and perspectives, and for names that nothing refers to. A text edit doesn't update formulas, relationships, sort columns, hierarchies, perspectives, translations, role filters or visuals: you have to change each reference yourself.

1. Save the project in Desktop.
2. Find the names. Run this in PowerShell from the `.SemanticModel` folder. It lists each declaration that starts or ends with a space:

   ```powershell
   $names = "^\s*(table|column|measure|hierarchy|partition|perspective)\s+('\s|'([^']|'')*\s'\s*(=|$))"
   Get-ChildItem -Recurse -Filter *.tmdl | Select-String $names
   ```

3. Remove the space inside the quotes, then search the whole project, the report's files included, for the old name and correct every reference to it. If you rename a table, also correct its `ref table` line in `model.tmdl`. Leave `sourceColumn` alone unless you also change the query.
4. Save the file and select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.
5. Check that the tables you changed still show data. If one is empty, refresh it.

If a script refreshes a partition or table by name, change the name there too.

[**TMDL view**](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view) can also rename, if you script the object's parent: the table for a column, the whole model for a table. Microsoft warns that this may break visuals that use the field.

### At the source

If the spaces come from the headers of a table you are only now adding, trim them all in Power Query before anything uses the columns:

```powerquery
let
    Source = Csv.Document(File.Contents("C:\Data\Sales 2027.csv"), [Delimiter = ",", Encoding = 65001]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    TrimmedNames = Table.TransformColumnNames(Headers, Text.Trim)
in
    TrimmedNames
```

On a table that's already in use, this changes the columns the query returns and can break what depends on them. Rename in the model instead.

### Check the result

Run TrailsBI again: the finding should be gone. If a report that TrailsBI reads still uses the old name, look for it under [Fields missing from the semantic model](missing-fields.md). `trailsbi diff` compares the versions before and after, so you can see that only the names and their references changed.

## When to leave it

There's no reason to want the space, but the rename can wait. If many reports outside your control use the name, the risk of breaking them can be greater than the benefit. Plan it with the people who own those reports, or do it together with another change to the same objects.

## Good to know

- **You get two findings for one name.** [Trim object names](trim-object-names.md) makes the same check on more kinds of object: also calculation items, roles, hierarchy levels, shared expressions and parameters, DAX functions, data sources and the model's name. One rename clears both findings.
- **A table and its partition can both be reported**, because they often have the same name. Each has its own name in the file, so check the partition after you rename the table.
- **Display folders aren't checked**, by this rule or the other one.
- **A non-breaking space, tab or line break counts as a space here.** A non-breaking space often comes with text copied from a web page. It looks like a normal space, so retype the name instead of pasting it.
- **Zero-width spaces aren't reported.** If a name looks right but a formula can't find it, retype the name anyway.

## Related rules

- [Trim object names](trim-object-names.md)
- [Object names must not contain special characters](special-chars-in-object-names.md)
- [Avoid invalid characters in names](avoid-invalid-name-characters.md)
- [Partition name should match table name for single partition tables](partition-name-should-match-table-name-for-single-partition-tables.md)

## Links

- [Rename an Analysis Services tabular model table or column](https://learn.microsoft.com/analysis-services/tabular-models/rename-a-table-or-column-ssas-tabular)
- [DAX syntax](https://learn.microsoft.com/dax/dax-syntax-reference)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
- [Trim Leading and Trailing Spaces from Object Names (Tabular Editor)](https://docs.tabulareditor.com/en/kb/bpa-trim-object-names.html)
