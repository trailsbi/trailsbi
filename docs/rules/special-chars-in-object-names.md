# Object names must not contain special characters

A name in the model contains a tab or a line break. It looks like a space, so formulas and scripts typed with a normal space don't match the name.

## What it checks

The names of tables, columns, measures, hierarchies, partitions, calculation items and perspectives, hidden ones included. A name is reported if it has a tab, a line feed or a carriage return anywhere in it.

"Special characters" means only those three. Punctuation, currency signs, accents and emoji are fine for this rule: `Margin %` and `Sales (€)` aren't reported.

The finding gives the kind of object, its name, and its table if it has one. It has no note, so it doesn't say which character it is or where. The name often looks as if it has a normal space.

## Why it matters

This is mostly a nuisance for the people who work on the model. The character doesn't change your numbers, speed or size.

- **Formulas.** The character is part of the name. If a column is called `Net`, tab, `Amount`, someone who types `Sales[Net Amount]` with a space gets an error, and the two names can look the same on screen.
- **Lookalikes.** A name with a tab and the same name with a space can exist side by side. People then don't know which one to pick.
- **Scripts and files.** Anything outside the model that names the object needs the exact character. TMDL also uses tabs and line ends for its own structure, so such names are easy to damage in a text editor or a merge.

The character usually comes from a column header. In Excel, a header typed on two lines with Alt+Enter has a line feed in it. It can also come from a name pasted from a spreadsheet, a document or a web page.

## Example

The column header in an export has a tab between the two words. The character is invisible, so `⇥` stands for it here.

Before:

```tmdl
table Sales

	measure 'Total Net⇥Amount' = SUM(Sales[Net⇥Amount])
		formatString: #,##0

	column 'Net⇥Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: Net⇥Amount
```

After:

```tmdl
table Sales

	measure 'Total Net Amount' = SUM(Sales[Net Amount])
		formatString: #,##0

	column 'Net Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: Net⇥Amount
```

Both names have a normal space, and the formula uses the new column name. `sourceColumn` keeps the tab, because it has to match the column that the query returns. The rule doesn't check it. If you rename in Desktop instead, it may add a rename step to the query, and then `sourceColumn` changes too.

## How to fix it

**This is a rename, so it can break reports.** Reports in other files that use this model keep asking for the old name. Before you start, open TrailsBI's Lineage view to see what uses the object, and list the other reports connected to the model.

Also check that the name with a normal space isn't taken. If it is, compare the two objects, and give one a different name or move its users to the other.

### In Power BI Desktop

1. In the **Data** pane, right-click the table, column, measure or hierarchy and select **Rename**.
2. Delete the whole name, type it again with normal spaces, and press Enter. Don't paste the old name back: the character comes with it.
3. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report.
4. Publish, then open the other reports connected to the model and replace the field where a visual is broken.

Some objects are renamed elsewhere:

- **Calculation items**: in **Model view**, double-click the item in the **Data** pane. Slicers, filters and formulas can select an item by its text, and renaming doesn't change that text. Check each one that uses the item.
- **Partitions and perspectives**: use TMDL.

### In the TMDL files

A text edit changes only what you edit. You have to correct every reference yourself: formulas, relationships, `sortByColumn`, hierarchy levels, perspectives, translations, role filters and the visuals in the report's files.

1. Save the project in Desktop.
2. List the names that have a tab. Run this in PowerShell from the `.SemanticModel` folder. It prints the file and line, with `<TAB>` in place of each tab in the declaration:

   ```powershell
   $name = "^\s*(table|column|measure|hierarchy|partition|calculationItem|perspective)\s+'([^'\t]|'')*\t"
   Get-ChildItem -Recurse -Filter *.tmdl | Select-String $name | ForEach-Object {
       "$($_.Path):$($_.LineNumber) " + ($_.Line.Trim() -replace "\t", '<TAB>')
   }
   ```

3. Replace the tab with a space, then search the project for the old name and correct each reference. In the report's JSON files a tab is written as `\t`. If you rename a table, also correct its `ref table` line in `model.tmdl`. Leave `sourceColumn` alone unless you also change the query.
4. Save the files and select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

If the project has a `model.bim` file instead, the PowerShell search finds nothing. Search that file for `\t`, `\n` and `\r` on the lines that start with `"name"`. Close the project in Desktop before you edit it.

**TMDL view** can rename too, if you script the object's parent: the table for a column, the whole model for a table. Microsoft warns that this may break visuals that use the field.

### At the source

If you are only now adding the table, clean the headers in Power Query before anything uses the columns:

```powerquery
let
    Source = Excel.Workbook(File.Contents("C:\Data\Sales 2027.xlsx"), null, true),
    Sheet = Source{[Item = "Sales", Kind = "Sheet"]}[Data],
    Headers = Table.PromoteHeaders(Sheet, [PromoteAllScalars = true]),
    CleanNames = Table.TransformColumnNames(
        Headers,
        each Text.Combine(List.Select(Text.SplitAny(_, "#(tab)#(cr)#(lf)"), each _ <> ""), " ")
    )
in
    CleanNames
```

This puts one space where the tab or line break was. `Text.Clean` is shorter, but it removes the character and puts nothing in its place, so the words run together: `NetAmount`.

On a table that's already in use, this step changes the columns the query returns and can break what depends on them. Rename in the model instead.

### Check the result

Run TrailsBI again: the finding should be gone. `trailsbi diff` compares the versions before and after, so you can see that only the names and their references changed.

## When to leave it

- Many reports outside your control use the name. The character costs less than broken reports, so wait until you change the model for another reason, and tell the people who own those reports.
- Someone added a line break on purpose, to make a header wrap in a table visual. **Rename for this visual** in the report changes the label without touching the model.

## Good to know

- **A line break can be missed in a TMDL project.** TrailsBI reads a TMDL name from one line. If a quoted name runs over two lines in the file, this rule doesn't report it, and TrailsBI doesn't see that object at all. Names in a `model.bim` file, where a line break is written as `\n`, are checked in full.
- **One character can give several findings.** If the tab is at the start or end of the name, [Trim object names](trim-object-names.md) reports it too, and so does [Objects should not start or end with a space](objects-should-not-start-or-end-with-a-space.md), except for calculation items. One rename clears them all.
- **Some names aren't checked**: roles, hierarchy levels, shared expressions and parameters, DAX functions, data sources and the model itself. [Trim object names](trim-object-names.md) covers them, but only for a character at the start or end of the name.
- **Other invisible characters** have their own rule: [Avoid invalid characters in names](avoid-invalid-name-characters.md). It leaves out tabs and line breaks. Neither rule reports a non-breaking space in the middle of a name.

## Related rules

- [Avoid invalid characters in names](avoid-invalid-name-characters.md)
- [Trim object names](trim-object-names.md)
- [Objects should not start or end with a space](objects-should-not-start-or-end-with-a-space.md)

## Links

- [DAX syntax](https://learn.microsoft.com/dax/dax-syntax-reference)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Table.TransformColumnNames](https://learn.microsoft.com/powerquery-m/table-transformcolumnnames)
- [M Language lexical structure](https://learn.microsoft.com/powerquery-m/m-spec-lexical-structure)
