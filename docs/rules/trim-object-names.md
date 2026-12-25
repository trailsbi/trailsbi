# Trim object names

A name in the model starts or ends with a space. It's hard to see, and formulas, scripts and searches that leave the space out don't match the name.

## What it checks

The names of tables, columns, measures, hierarchies and their levels, partitions, calculation items, roles, perspectives, shared expressions (queries and parameters that aren't tables), DAX functions, data sources and the model itself. Hidden objects count too. A name is reported if its first or last character is a space. Other blank characters there count too, such as a non-breaking space, a tab or a line break.

The finding gives the kind of object, its name, and its table if it has one. For a hierarchy level that's the table, not the hierarchy. The finding has no note, so it doesn't say which end the space is on. Spaces inside a name are fine, also two in a row.

## Why it matters

This is mostly a nuisance for the people who work on the model. The space doesn't change your numbers, speed, size or refresh.

- **Formulas.** DAX accepts such a name inside brackets or single quotes, but the space is part of it. If the measure is called `Net Sales` with a space at the end, someone who types `[Net Sales]` gets an error, and the two names look the same on screen.
- **Lookalikes.** `Net Sales` and `Net Sales` with a space can exist side by side. People then don't know which one to pick.
- **Order.** A space at the start can move a field away from where people look for it in an alphabetical list.
- **Scripts.** Anything outside the model that names the object, such as a refresh script or a deployment rule for a parameter, needs the exact name.

The space usually comes from copying a name, from a source column header, or from duplicating an object and deleting only the word "copy" at the end.

## Example

Before:

```tmdl
table Sales

	measure 'Net Sales ' = SUM(Sales[ Net Amount])
		formatString: #,##0

	measure 'Net Sales per Order' = DIVIDE([Net Sales ], DISTINCTCOUNT(Sales[Order ID]))

	column ' Net Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: " Net Amount"

	column 'Order ID'
		dataType: int64
		summarizeBy: none
		sourceColumn: Order ID
```

After:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])
		formatString: #,##0

	measure 'Net Sales per Order' = DIVIDE([Net Sales], DISTINCTCOUNT(Sales[Order ID]))

	column 'Net Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: " Net Amount"

	column 'Order ID'
		dataType: int64
		summarizeBy: none
		sourceColumn: Order ID
```

The measure loses the space at its end and the column the one at its start. Both formulas use the new names. `sourceColumn` keeps its space, because it has to match the column that the query returns. The rule doesn't check it.

## How to fix it

**This is a rename, so it can break reports.** Reports in other files that use this model keep asking for the old name, with the space. Before you start, open TrailsBI's Lineage view to see what uses the object, and list the other reports connected to the model.

Also check that the name without the space isn't taken. If it is, you have two objects that look alike: compare them, and give one a different name or move its users to the other.

### In Power BI Desktop

1. In the **Data** pane, right-click the table, column, measure or hierarchy and select **Rename**.
2. Delete the whole name, type it again without the space, and press Enter.
3. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report.
4. Publish, then open the other reports connected to the model and replace the field where a visual is broken.

Some objects are renamed elsewhere:

- **Calculation items**: in **Model view**, double-click the item in the **Data** pane. Slicers, filters and formulas can select an item by its text, and renaming doesn't change that text. Check each one that uses the item.
- **Roles**: **Manage roles** on the **Modeling** tab. Members are added in the Power BI service, so after you publish, open **Security** on the semantic model and check that the role still has them. If an app embeds the report and passes role names, change the name there too.
- **Shared queries and parameters** (kind "expression"): select **Transform data**, right-click the query in the **Queries** pane and select **Rename**, then check the queries that use it. If a deployment pipeline has a rule for the parameter, set the rule up again: a rule whose parameter was changed or removed [makes the deployment fail](https://learn.microsoft.com/fabric/cicd/deployment-pipelines/create-rules).
- **Hierarchy levels, partitions, perspectives, data sources and the model**: use TMDL. A level has its own name, so check it even after you rename its column. Visuals that show the hierarchy ask for the level by that name.

### In the TMDL files

This is quicker for many names at once, but a text edit changes only what you edit. You have to correct every reference yourself: formulas, relationships, `sortByColumn`, hierarchy levels, perspectives, translations, role filters, Power Query code and the visuals in the report's files.

1. Save the project in Desktop.
2. List the names. Run this in PowerShell from the `.SemanticModel` folder. It prints the file and line of each one:

   ```powershell
   $name = "^\s*(table|column|measure|hierarchy|level|partition|calculationItem|role|perspective|expression|function|dataSource|model)\s+'(\s([^']|'')*|([^']|'')*\s)'(?!')"
   Get-ChildItem -Recurse -Filter *.tmdl | Select-String $name | ForEach-Object {
       "$($_.Path):$($_.LineNumber) $($_.Line.Trim())"
   }
   ```

3. Remove the space inside the quotes, then search the project for the old name and correct each reference. In `model.tmdl`, also correct the `ref` line of a renamed object, such as `ref table`, and its name in the `PBI_QueryOrder` annotation if it's there. Leave `sourceColumn` alone unless you also change the query.
4. Save the files and select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

**TMDL view** can rename too, if you script the object's parent: the table for a column, the whole model for a table. Microsoft warns that this may break visuals that use the field.

### At the source

If you are only now adding a table whose column headers have spaces around them, clean them in Power Query before anything uses the columns:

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

Run TrailsBI again: the finding should be gone. `trailsbi diff` compares the versions before and after, so you can see that only the names and their references changed.

## When to leave it

- Many reports outside your control use the name. The space costs less than broken reports, so wait until you change the model for another reason, and tell the people who own those reports.
- Someone added the space on purpose, for example to move a field to the top of a list or to give two fields the same label in a visual. It works, but a display folder, or **Rename for this visual** in the report, does the same without the trap in formulas.

## Good to know

- **Two findings for one space.** For tables, columns, measures, hierarchies, partitions and perspectives, [another rule](objects-should-not-start-or-end-with-a-space.md) reports the same name. One rename clears both. Only this rule covers the other kinds.
- **The model's name is the one in `model.tmdl`**, usually `Model`. The name you see in the workspace is a different one, and this rule doesn't check it.
- **DAX functions are rarely listed.** Their names can't [contain spaces](https://learn.microsoft.com/dax/best-practices/dax-user-defined-functions), so a finding here points to a mistake in the file.
- **Display folders aren't checked.**
- **Zero-width spaces aren't reported.** If a name looks right but a formula can't find it, retype the name anyway.
- **It's about names, not data.** Spaces around the values in a column are a different problem, and this rule doesn't look at them.

## Related rules

- [Objects should not start or end with a space](objects-should-not-start-or-end-with-a-space.md)
- [Object names must not contain special characters](special-chars-in-object-names.md)
- [Avoid invalid characters in names](avoid-invalid-name-characters.md)

## Links

- [DAX syntax: naming requirements](https://learn.microsoft.com/dax/dax-syntax-reference)
- [Trim Leading and Trailing Spaces from Object Names (Tabular Editor)](https://docs.tabulareditor.com/en/kb/bpa-trim-object-names.html)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
