# Hide fact table columns

A number column that a measure already aggregates is still visible, so report authors can pick the raw column instead of the measure.

## What it checks

TrailsBI reports a column when all of these are true:

- its data type is whole number, decimal number or fixed decimal number (`int64`, `double` or `decimal` in TMDL)
- the column and its table are both visible
- a measure in the model aggregates it directly, with the table name in front, as in `SUM(Sales[Quantity])`

The functions that count are `SUM`, `AVERAGE`, `MIN`, `MAX`, `COUNT`, `COUNTBLANK`, `DISTINCTCOUNT`, `VALUES`, `DISTINCT`, `AVERAGEA`, `COUNTA`, `MINA` and `MAXA`. The call can be anywhere in the measure's formula.

Each finding names the column and its table. It has no note, so it doesn't say which measure aggregates the column.

Despite the name, the rule doesn't check that the table is a fact table. A number column in `Product` is reported too if a measure aggregates it.

## Why it matters

With both `Quantity` and `Total Quantity` in the **Data** pane, an author has to guess which one to use. If they drag the column into a visual, Power BI aggregates it with the column's default, usually a sum. That is an implicit measure, and it can differ from yours:

- **Logic is skipped.** If your measure leaves out cancelled orders, the column's sum still includes them. Two reports then show two totals under similar names.
- **The aggregation can be wrong.** A sum of unit prices means nothing, but it looks like a number.
- **Calculation items don't apply** to implicit measures.

Hiding the column leaves one obvious choice. It doesn't change any number, the model's size or its speed. If you build the only report on the model yourself, this is mostly tidiness. It matters more when other people build reports on it.

## Example

**Before:** the measures and the columns they aggregate are all visible.

```tmdl
table Sales

	measure 'Total Quantity' = SUM(Sales[Quantity])
		formatString: #,0

	measure 'Average Unit Price' = AVERAGE(Sales[Unit Price])
		formatString: #,0.00

	column Quantity
		dataType: int64
		summarizeBy: sum
		sourceColumn: Quantity

	column 'Unit Price'
		dataType: decimal
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: UnitPrice
```

**After:** both columns have `isHidden`. Authors see only the two measures, which give the same results as before.

```tmdl
table Sales

	measure 'Total Quantity' = SUM(Sales[Quantity])
		formatString: #,0

	measure 'Average Unit Price' = AVERAGE(Sales[Unit Price])
		formatString: #,0.00

	column Quantity
		dataType: int64
		isHidden
		summarizeBy: sum
		sourceColumn: Quantity

	column 'Unit Price'
		dataType: decimal
		isHidden
		formatString: #,0.00
		summarizeBy: sum
		sourceColumn: UnitPrice
```

## How to fix it

Measures, relationships and visuals that use the column keep working after you hide it. One thing does break: **a verified answer for Copilot stops working if it uses a hidden field**, also when the field is only in a filter. You can't change the visual of an existing verified answer. Before you hide the column, delete the answer under **Prep data for AI** > **Verified answers** and set it up again from a visual that uses the measure.

1. Open TrailsBI's Lineage view and find the column. It shows the measures that use it and the visuals that use it directly.
2. Check that the measures cover what people need. If authors use both the sum and the average of the column, create a measure for each: right-click the table in the **Data** pane and select **New measure**.
3. In visuals that use the column as a value, replace it with the measure. Compare the totals: if they differ, the measure has logic that the column's sum didn't, so find out which number is right. You can do this step after hiding the column, but don't skip it, because old visuals keep their own aggregation.
4. Hide the column. In **Report view**, right-click it in the **Data** pane and select **Hide**. In **Model view**, you can select several columns with **Ctrl** and turn on **Is hidden** in the **Properties** pane.
5. Run TrailsBI again: the finding should be gone. `trailsbi diff` against the earlier version lists each column whose visibility changed.

### In TMDL

Add a line with `isHidden` under the column, as in the example. In **TMDL view**, drag the table into the editor, add the lines, and select **Apply**.

In a PBIP project, you can also edit `definition/tables/<table>.tmdl`. Save your work in Desktop first, edit the file, then select **Apply external changes** in Desktop (August 2026 release or later). It discards anything you haven't saved there. With an older version, close the project before you edit.

## When to leave it

- **People group or filter by the column.** An order number that a measure counts with `DISTINCTCOUNT` can also be a useful column in a table visual. The same goes for a customer's age or a product's list price in a slicer. Keep it visible and set **Summarization** to **Don't summarize** on the **Column tools** tab, so that nobody adds it up by accident. This finding stays.
- **People explore the data themselves** and want to choose between sum, average and maximum of a column that is safe to add up.
- **A verified answer needs the column** and can't use a measure instead.

## Good to know

- **Hiding isn't security.** Someone who builds a report in Desktop on a live connection to the model can show hidden fields. To keep a column from certain viewers, use object-level security.
- **Some columns are missed.** The rule doesn't see `SUMX(Sales, Sales[Quantity] * Sales[Unit Price])`, `SUM([Quantity])` without the table name, functions that aren't in the list above, such as `MEDIAN`, or an aggregation inside a DAX function that the measure calls. It also doesn't look at measures defined only in a report, or at columns whose data type isn't written in the model file. Check the other number columns of the table while you are there.
- **The default summarization makes no difference here.** A column set to **Don't summarize** is still reported, and so is one in a model with **Discourage implicit measures** turned on. That setting already blocks adding a column to a visual directly as a value, so hiding then only makes the list shorter.
- **Hiding clears other findings too**, such as [Do not summarize numeric columns](numeric-column-summarize-by.md). It can also bring a new one, [Set IsAvailableInMdx to false on non-attribute columns](isavailableinmdx-false-nonattribute-columns.md), because that rule looks at hidden columns. Read that page before you change the setting.
- **Copilot's data schema** starts out without fields that are hidden in the model. The measures are what it should use, so keep those visible.

## Related rules

- [Do not summarize numeric columns](numeric-column-summarize-by.md)
- [Hide foreign keys](hide-foreign-keys.md)
- [Numeric columns with no explicit measure](ai-implicit-only-columns.md)
- [Set IsAvailableInMdx to false on non-attribute columns](isavailableinmdx-false-nonattribute-columns.md)

## Links

- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Create calculation groups](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
- [Prepare your data for AI: Verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
- [Object-level security (OLS) with Power BI](https://learn.microsoft.com/fabric/security/service-admin-object-level-security)
