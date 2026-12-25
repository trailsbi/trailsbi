# First letter of objects must be capitalized

A name in the model starts with a lowercase letter. Your numbers don't change, but report authors and readers see an inconsistent field list.

## What it checks

The first character of the names of:

- tables, including calculated tables and calculation groups
- measures
- hierarchies
- calculated columns, and the columns of calculated tables

A name is reported if that character is a lowercase letter, accented letters included. Hidden objects count too.

Columns loaded from a data source aren't checked, even when their names are in lowercase.

The finding gives the kind of object, its name, and its table if it has one. It has no note.

## Why it matters

This is cosmetic. It doesn't affect results, speed, size or refresh, and formulas work either way: DAX treats `[total sales]` and `[Total Sales]` as the same name.

What it affects is how the model reads. Names show up in the **Data** pane, and by default in column headers, axis titles and tooltips. A list with `total sales` next to `Net Margin` looks unfinished, and authors end up correcting the label in one visual after another.

A lowercase first letter can also be a sign of a name that came straight from code or a source system, such as `salesAmt` or `dim_product`. Those need a better name, not only a capital.

## Example

Before:

```tmdl
table sales

	measure 'total sales' = SUM(sales[Net Amount])
		formatString: #,##0

	measure 'Sales per Order' = DIVIDE([total sales], DISTINCTCOUNT(sales[Order ID]))
		formatString: #,##0.00

	column 'large order' = IF(sales[Net Amount] >= 500, "Yes", "No")
		dataType: string
		summarizeBy: none

	column 'Net Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: net_amount

	column 'Order ID'
		dataType: int64
		summarizeBy: none
		sourceColumn: order_id
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Net Amount])
		formatString: #,##0

	measure 'Sales per Order' = DIVIDE([Total Sales], DISTINCTCOUNT(Sales[Order ID]))
		formatString: #,##0.00

	column 'Large Order' = IF(Sales[Net Amount] >= 500, "Yes", "No")
		dataType: string
		summarizeBy: none

	column 'Net Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: net_amount

	column 'Order ID'
		dataType: int64
		summarizeBy: none
		sourceColumn: order_id
```

The table, the measure and the calculated column start with a capital, and the formulas use the new names. `sourceColumn` stays as it is, because it has to match the column that the query returns.

## How to fix it

**This is a rename, so treat it as one that can break reports.** Reports in other files that use the model keep the old name. DAX ignores the difference between `total sales` and `Total Sales`, but Microsoft doesn't say that everything that reads the model does. If you change more than letter case, for example `salesAmt` to `Sales Amount`, expect visuals in those reports to break.

Before you start, open TrailsBI's Lineage view to see what uses the object, and list the other reports connected to the model.

### In Power BI Desktop

1. In the **Data** pane, right-click the table, measure, column or hierarchy and select **Rename**.
2. Type the name with a capital first letter and press Enter. If the rest of the name is unclear too, correct it now, so you rename once.
3. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report.
4. Publish, then open the other reports connected to the model and replace the field where a visual is broken.

### In TMDL view

This is quicker for many measures in one table. Desktop doesn't update the report when you rename this way, and Microsoft warns that visuals using the field may break.

1. Open **TMDL view** and drag the table from the **Data** pane into the editor. To rename a table itself, script the whole semantic model.
2. Press Ctrl+F, open the replace box, and turn on regular expressions and **Match Case**. Without **Match Case**, the search also stops at names that already have a capital.
3. Find `(^\s+measure\s+'?)([a-z])` and replace it with `$1\u$2`. The `\u` makes the next letter a capital. Go through the matches one at a time, so you can skip names that should stay as they are. `[a-z]` doesn't find accented letters: change those by hand.
4. Select **Preview** to see the changes, then **Apply**.
5. Open each report page that uses the measures and check the visuals.

### In the project's files

You can also edit the `.tmdl` files under `definition/tables`. A text edit changes only what you edit, so search the project for the old name and correct the references as well: formulas, sort columns, relationships, hierarchy levels, perspectives, translations, role filters and the visuals in the report's files. For a table, also correct its `ref table` line in `model.tmdl`, and its name in the `PBI_QueryOrder` annotation if it's there.

Save the project in Desktop before you start. Afterwards, save the files and select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

### Check the result

Run TrailsBI again: the finding should be gone. `trailsbi diff` compares the versions before and after and lists each rename. It ignores letter case when it matches visuals to fields, so it won't warn about a visual that still has the old case. Open the reports to be sure.

## When to leave it

- **The lowercase letter is correct**, as in `iPhone Sales`, `eCommerce Orders` or `pH Value`.
- **Your team has another convention**, such as a lowercase prefix for hidden helper measures. Being consistent matters more than the capital.
- **Many reports outside your control use the name.** A capital letter isn't worth the risk. Change it when you rename the object for another reason.
- **Only you see the object.** On a hidden helper, nobody else notices.

## Good to know

- **Only the first character counts.** `Total sales` and `Sales_amt` pass.
- **Names that start with something else pass**: a digit, a symbol, an underscore or a space, as in `1st order`, `% margin` or `_base`. So do names in scripts without capitals, such as Arabic.
- **Some objects aren't checked**: hierarchy levels, calculation items, partitions, roles, perspectives, DAX functions, and shared queries and parameters.
- **Imported columns need your own look.** `net_amount` as a column name isn't reported here. If it's visible, [Technical names on visible objects](ai-technical-names.md) reports it for its underscore. A plain `amount` isn't reported by either rule.

## Related rules

- [Technical names on visible objects](ai-technical-names.md)
- [Abbreviations in visible names](ai-abbreviations.md)
- [Trim object names](trim-object-names.md)

## Links

- [DAX syntax: naming requirements](https://learn.microsoft.com/dax/dax-syntax-reference)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
- [Basic editing in Visual Studio Code: case changing in regex replace](https://code.visualstudio.com/docs/editing/codebasics)
