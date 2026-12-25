# Identifier columns that will be summed

Power BI adds up number columns by default. For an ID, a code or a year, that total means nothing, yet it can end up in a visual or an AI answer.

## What it checks

TrailsBI reports a column when all of these are true:

- its data type is whole number, decimal number or fixed decimal number (`int64`, `double` or `decimal` in TMDL)
- its default summarization is anything other than **Don't summarize** (`summarizeBy: none`)
- the column and its table are visible in the model, and neither is set to `Hidden` in the AI data schema (`Copilot/schema.json`)
- its name looks like an identifier

These names count:

| Name | Examples |
|---|---|
| has the word "ID", "Year", "Zip" or "Postal" anywhere | `Order ID`, `ID Customer`, `OrderYear`, `Postal Area` |
| has "Key" or "SK" as its last word | `CustomerKey`, `Product_SK` |
| ends in the letters "code" | `Currency Code`, `Postcode` |
| ends in "month no", "month num" or "month number", also written together or with `_` | `Month Number`, `MonthNo` |

A space, an underscore or a capital letter starts a new word, so `Order Year`, `Order_Year` and `OrderYear` are the same to the rule. `Amount Paid` and `Turkey` aren't listed, because "id" and "key" are only parts of a word there.

Each finding names the column and its table. The note gives the current setting, such as "summarizes by sum" or "summarizes by count". "Summarizes by default" means that the model file has no `summarizeBy` for the column. Power BI then uses its own default, which is a sum for numbers.

## Why it matters

Default summarization tells Power BI what to do when someone adds the column to a visual as a value. Put `Order Year` in a table with ten orders from 2027 and you can get 20,270 instead of 2027. A sum of order IDs is just as empty, but it looks like a real amount.

People usually notice a total like that. In an answer from Copilot or a Fabric data agent it's easier to miss, because the reader may see only the final number. Microsoft advises setting a suitable default summarization on number columns for data agents. It doesn't say how much weight the AI gives the setting, so treat it as a clear signal, not a guarantee.

The change doesn't affect model size, refresh or the results of measures. It takes a few seconds per column.

## Example

**Before:** all three columns are summed by default. Only the total of `Quantity` means anything.

```tmdl
table 'Order Lines'

	column 'Order ID'
		dataType: int64
		summarizeBy: sum
		sourceColumn: OrderID

	column 'Order Year'
		dataType: int64
		summarizeBy: sum
		sourceColumn: OrderYear

	column Quantity
		dataType: int64
		summarizeBy: sum
		sourceColumn: Quantity
```

**After:** the ID and the year are no longer summed, and a measure gives the number people want from the ID, which is how many orders there are.

```tmdl
table 'Order Lines'

	measure Orders = DISTINCTCOUNT('Order Lines'[Order ID])
		formatString: #,0

	column 'Order ID'
		dataType: int64
		summarizeBy: none
		sourceColumn: OrderID

	column 'Order Year'
		dataType: int64
		summarizeBy: none
		sourceColumn: OrderYear

	column Quantity
		dataType: int64
		summarizeBy: sum
		sourceColumn: Quantity
```

This rule doesn't report `Quantity`, because its name doesn't look like an identifier.

## How to fix it

Visuals you already have store their own aggregation. They keep working, but a wrong total in one of them also stays until you correct that visual.

1. If people count the column, for example to get the number of orders or customers, create a measure first. Right-click the table in the **Data** pane, select **New measure**, and use `DISTINCTCOUNT`, as in the example.
2. Select the column in the **Data** pane. On the **Column tools** tab, set **Summarization** to **Don't summarize**.
3. Decide whether anyone needs to see the column. Keep years, and numbers people look up, such as an order number. If it's only a key for a relationship, right-click it and select **Hide**. Relationships, measures and visuals that use it keep working. Verified answers for Copilot don't work with hidden fields, so keep a column visible if one uses it.
4. Look for visuals that already add it up. TrailsBI's Lineage view shows which visuals use the column. In each one, select the arrow next to the field and choose **Don't summarize**, or replace the field with the measure.
5. Run TrailsBI again to see that the finding is gone. `trailsbi diff` against the earlier version should show only the new summarization, any measure you added and any column you hid. It may warn that visuals using the column can show different numbers. Measures give the same results as before, so check the visuals that use the column directly.

For several columns, use **TMDL view**: drag the table into the editor, set this line in each column, and select **Apply**.

```tmdl
		summarizeBy: none
```

If a column has no `summarizeBy` line, add one. In a PBIP project, you can make the same edit in `definition/tables/<table>.tmdl`. Save your work in Desktop first, edit the file, then select **Apply external changes** in Desktop, which discards anything unsaved there. Versions before August 2026 need the project closed and opened again.

## When to leave it

- The name only looks like an identifier. `Year to Date Sales` is listed because it has the word "Year". If the column is an amount that is safe to add up, the setting is right.
- You want the column counted by default, and its summarization is **Count** or **Count (Distinct)**. That isn't a wrong total. A measure is still clearer, because it has a name and people can't change its calculation in a visual.

## Good to know

- **It goes by the name.** Identifiers with other names aren't found: `Invoice No`, `Line Number`, `Quarter Number`, `Week Number`, `Day`, `Phone`. Neither are names written together in lower case, such as `customerid` and `fiscalyear`, or plurals such as `Order IDs`. Check those yourself, or use [Do not summarize numeric columns](numeric-column-summarize-by.md), which goes by the data type and not the name.
- **It's a default, not a lock.** A report author can still choose **Sum** in a visual, and an AI can still write a sum in DAX.
- **Discourage implicit measures doesn't clear it.** With that model setting on, people can't drag the column in as a value, but this rule still reports the column.
- **Hiding clears it too.** The rule skips hidden columns, hidden tables and what the AI data schema hides. The AI data schema doesn't change what report authors see, so for them the column is still summed.
- **Text columns aren't checked.** Codes with leading zeros, such as many postal codes, belong in a text column anyway. Change the type in Power Query, where the zeros can still be kept, and change both sides if the column is in a relationship.
- **Some columns aren't seen.** If the model file doesn't state a data type, which can happen with calculated columns, the rule can't tell that the column is a number.

## Related rules

- [Do not summarize numeric columns](numeric-column-summarize-by.md)
- [Visible key and ID columns](ai-visible-keys.md)
- [Numeric columns with no explicit measure](ai-implicit-only-columns.md)
- [Hide foreign keys](hide-foreign-keys.md)

## Links

- [Work with aggregates (sum, average, and so on) in Power BI](https://learn.microsoft.com/power-bi/create-reports/service-aggregates)
- [Tutorial: Create your own measures in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-tutorial-create-measures)
- [Best practices to optimize Q&A](https://learn.microsoft.com/power-bi/natural-language/q-and-a-best-practices)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/data-agent-semantic-model-sources)
