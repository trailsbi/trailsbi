# Avoid invalid characters in names

A name in the model holds an invisible control character. It can make publishing or deployment fail, and it makes the field hard to refer to.

## What it checks

The names of tables, columns, measures, hierarchies and their levels, partitions, calculation items, roles, perspectives, shared expressions and parameters, DAX functions, data sources and the model itself. Hidden objects count too. A name is reported if it contains a control character: one with a code from 0 to 31, or from 127 to 159. Tabs and line breaks are left out. For most kinds of object, [another rule](special-chars-in-object-names.md) reports those.

The finding gives the kind of object, its name, and its table if it has one. It has no note, so it doesn't say which character it is or where. The name can look normal in the finding, or like two words run together.

Accents, emoji, currency signs and punctuation are not control characters, and this rule doesn't report them.

## Why it matters

**Deployment.** Tabular Editor's documentation warns that the Power BI service or Analysis Services may reject a model with such a name. Microsoft's naming rules for tabular tables and columns also exclude control characters. One reason they cause trouble is that tools often deploy models through XML, and XML 1.0 doesn't allow the ones below 32. It does allow 127 to 159, so those are less likely to stop a deployment.

**People.** `[Net Amount]` typed by hand doesn't match a name with a hidden character in it. The formula fails, and both names can look the same on screen.

The character doesn't change your numbers or slow anything down. If the model already publishes and refreshes, this isn't an emergency, but fix it before more reports use the name.

These characters usually arrive with text pasted from a document or web page, from column headers in an export, or from a script that builds names.

## Example

A column header in an export has a unit separator (code 31) where a space should be. The character is invisible, so `␟` stands for it here.

Before:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net␟Amount])

	column 'Net␟Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: Net␟Amount
```

After:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	column 'Net Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: Net␟Amount
```

The column has a normal space in its name, and the measure uses the new name. `sourceColumn` keeps the character, because it has to match the column that the query returns. The rule doesn't check it. If you rename in Desktop instead, it may add a rename step to the query, and then `sourceColumn` changes too.

## How to fix it

**This is a rename, so it can break reports.** Reports in other files that use this model keep looking for the old name. Before you start, open TrailsBI's Lineage view to see what uses the object, and list the other reports connected to the model.

Two renames can go wrong without an obvious error:

- **Calculation items.** Slicers, filters and formulas select an item by its text, as in `'Time Intelligence'[Time Calculation] = "YOY%"`. Renaming the item doesn't change that text. Search for the old name and correct it.
- **Roles.** People are added to a role in the Power BI service, not in the file. After you publish, open **Security** on the semantic model and check that the renamed role still has its members. If an app embeds the report and passes role names, change them there too.

### In Power BI Desktop

1. In the **Data** pane, right-click the table, column, measure or hierarchy and select **Rename**.
2. Delete the whole name and type it again. Don't paste the old name back: the character comes with it.
3. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report.
4. Publish, then open the other reports connected to the model and replace the field where a visual is broken.

Other objects are renamed elsewhere:

- **Calculation items**: in **Model view**, double-click the item in the **Data** pane.
- **DAX functions**: in **Model view**, select **Model** at the top of the **Data** pane, then right-click the function and select **Rename**.
- **Roles**: **Manage roles** on the **Modeling** tab.
- **Shared expressions and parameters**: these are queries. Rename them in Power Query Editor.
- **Partitions, perspectives and data sources**: use TMDL.

### In the TMDL files

This suits partitions, perspectives and names that nothing refers to. A text edit doesn't update formulas, relationships, sort columns, hierarchies, perspectives, translations or visuals: you have to change each reference yourself.

1. Save the project in Desktop.
2. Find the characters. Run this in PowerShell from the `.SemanticModel` folder. It prints the file and line, with `<HERE>` in place of each character:

   ```powershell
   $bad = '[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]'
   Get-ChildItem -Recurse -Filter *.tmdl | Select-String $bad | ForEach-Object {
       "$($_.Path):$($_.LineNumber) " + ($_.Line -replace $bad, '<HERE>')
   }
   ```

3. Replace the character with a space, or delete it, in the object's name and in every reference to it. In the name of a DAX function, use an underscore: spaces aren't allowed there. Leave `sourceColumn` alone unless you also change the query.
4. Save the file and select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

**TMDL view** can rename too, if you script the object's parent: the table for a column, the whole model for a table. Microsoft warns that this may break visuals that use the field. Check the formulas in other tables as well.

### At the source

If the character comes from the column headers of a table you are only now adding, clean them in Power Query before anything uses the columns:

```powerquery
let
    Source = Csv.Document(File.Contents("C:\Data\Sales 2027.csv"), [Delimiter = ",", Encoding = 65001]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    CleanNames = Table.TransformColumnNames(Headers, Text.Clean)
in
    CleanNames
```

`Text.Clean` removes control characters and puts nothing in their place, so `Net␟Amount` becomes `NetAmount`. On a table that's already in use, this changes the columns the query returns and can break what depends on them. Rename in the model instead.

### Check the result

Run TrailsBI again: the finding should be gone. `trailsbi diff` compares the versions before and after, so you can see that only the names and their references changed.

## When to leave it

There's no good reason to keep the character. You can postpone the rename if the model deploys today and many reports outside your control use the name. Plan it with the people who own those reports.

## Good to know

- The PowerShell search also finds characters outside names, such as those in `sourceColumn`, formulas and descriptions. They don't cause this finding.
- Other invisible characters are not reported: non-breaking spaces and zero-width spaces, for example. If a name looks right but a formula can't find it, retype the name anyway.
- In a `model.bim` file, control characters below 32 are written as codes such as `\u001f`, `\b` or `\f`. The rule reads them, but the PowerShell search doesn't find them. Search the file for `\u00` first.

## Related rules

- [Avoid invalid characters in descriptions](avoid-invalid-description-characters.md)
- [Object names must not contain special characters](special-chars-in-object-names.md)
- [Trim object names](trim-object-names.md)

## Links

- [Avoid Invalid Characters in Object Names (Tabular Editor)](https://docs.tabulareditor.com/en/kb/bpa-avoid-invalid-characters-names.html)
- [Rename an Analysis Services tabular model table or column](https://learn.microsoft.com/analysis-services/tabular-models/rename-a-table-or-column-ssas-tabular)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Row-level security (RLS) with Power BI](https://learn.microsoft.com/fabric/security/service-admin-row-level-security)
