# Visible key and ID columns

Keys and IDs connect tables, but they rarely answer a question. Left visible, they give Copilot and report authors wrong fields to pick.

## What it checks

TrailsBI reports a column that people and Copilot can see, when at least one of these is true:

- **It's part of a relationship**, on either side, active or not. The note says "relationship column". A date/time column on the "one" side, such as `'Date'[Date]`, doesn't count: people ask by date.
- **Its name has a key word in it.** The note is empty if the column isn't in a relationship. TrailsBI splits names at spaces, underscores and capitals, then looks for these words in any letter case:

| Word | Examples |
|---|---|
| "ID" anywhere | `CustomerID`, `order_id`, `ID Customer` |
| "Key" as the last word | `Product Key`, `ProductKey` |
| "SK" as the last word | `CustomerSK`, `Customer_SK` |

Each finding names the column and its table. A column isn't listed if it's hidden in the model, if its table is hidden, or if either is set to `Hidden` in the AI data schema (`Copilot/schema.json`).

## Why it matters

When someone asks Copilot about the data, it chooses from the fields it's offered. A key adds a choice that is almost never right:

- **Wrong field.** Asked for sales by product, Copilot could group by `ProductKey` and return a list of numbers instead of names.
- **Wrong side.** `Sales[ProductKey]` and `Product[ProductKey]` look the same. With the usual single-direction relationship, a filter on the one in `Sales` doesn't reach other fact tables.
- **Meaningless totals.** A number column can be summed or averaged. The average of a customer ID says nothing.

Report authors have the same problem in the **Data** pane. The finding doesn't mean that any number is wrong today, and hiding a key makes nothing smaller or faster. If a key is a number that Power BI also adds up by default, fix that first: see [Identifier columns that will be summed](ai-summarized-identifiers.md).

## Example

`Sales` and `Product` are related on `ProductKey`. `Sales` also has an order ID.

**Before:** three findings. Both `ProductKey` columns have the note "relationship column", and `Order ID` is listed for its name.

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	column ProductKey
		dataType: int64
		summarizeBy: none
		sourceColumn: ProductKey

	column 'Order ID'
		dataType: int64
		summarizeBy: none
		sourceColumn: OrderID

	column 'Net Amount'
		dataType: decimal
		isHidden
		summarizeBy: none
		sourceColumn: NetAmount

table Product

	column ProductKey
		dataType: int64
		summarizeBy: none
		sourceColumn: ProductKey

	column 'Product Name'
		dataType: string
		summarizeBy: none
		sourceColumn: ProductName
```

**After:** the three columns have `isHidden`, and a new measure counts orders, which is what people wanted the ID for. No findings are left.

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	measure 'Order Count' = DISTINCTCOUNT(Sales[Order ID])
		formatString: #,0

	column ProductKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: ProductKey

	column 'Order ID'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: OrderID

	column 'Net Amount'
		dataType: decimal
		isHidden
		summarizeBy: none
		sourceColumn: NetAmount

table Product

	column ProductKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: ProductKey

	column 'Product Name'
		dataType: string
		summarizeBy: none
		sourceColumn: ProductName
```

## How to fix it

First decide for each column. **Don't hide everything on the list:** some IDs and dates are what people ask for.

| The column is | Do this |
|---|---|
| a key nobody asks about | hide it in the model |
| useful in reports, but not in AI answers | leave it out of the AI data schema only |
| a fact table's date with an active relationship to a visible date table | hide it in the model: people use the date table's date |
| an ID people type and recognize, or a date nothing else offers | leave it visible |

### Hide it in the model

Visuals, measures and relationships that use the column keep working. The exception is Copilot: a verified answer that uses a hidden field, also in a filter, stops being returned.

1. If the model has verified answers, check that none of them uses the column. They're under **Prep data for AI** on the **Home** ribbon, on the **Verified answers** tab.
2. Give people something better to use: the name from the dimension instead of the key, and a measure such as `Order Count` if they count the ID.
3. In **Model view**, right-click the column and select **Hide in report view**. Or select it and turn on **Is hidden** in the **Properties** pane.
4. If you had already set up the AI data schema, clear the column there too. Fields hidden in the model are left out automatically only when the schema is first set up.
5. Run TrailsBI again. Its Lineage view shows which visuals still use the column. `trailsbi diff` against the earlier version should show the visibility changes, plus any measure you added.

In TMDL, add `isHidden` to the column, as in the example. You can do this in **TMDL view**, then select **Apply**, or in `definition/tables/<table>.tmdl` of a PBIP project. If you edit the file while the project is open, save in Desktop first and select **Apply external changes** afterwards: it discards anything you haven't saved. Versions before August 2026 need the project closed and opened again.

### Leave it out of the AI data schema only

Report authors still see the column.

1. Select **Prep data for AI** on the **Home** ribbon, then **Simplify data schema**.
2. Clear the column. Keep it if a verified answer filters on it, or that answer may stop appearing.
3. Select **Apply**, save the project, then close and reopen the **Copilot** pane.
4. Ask a few of your usual questions and check the answers.

[No AI data schema](ai-no-schema.md) explains the schema, its file and how to deploy it.

## When to leave it

- **A date with only an inactive relationship**, such as `Sales[Ship Date]`. The date table doesn't filter by it unless a measure uses `USERELATIONSHIP`. Without such measures, the column is the only way to ask about shipping dates.
- **People know the ID and ask for it**, such as an order or invoice ID. Microsoft's advice is to keep useful business identifiers. Give it a clear name.
- **The key is also the label**, such as a country name or currency code that has no better column in its table.
- **Nobody uses Copilot or a data agent with the model, and you're its only report author.**

## Good to know

- **Some keys are missed.** Names in one run of letters, such as `customerid` or `CUSTOMERID`, plurals such as `Order IDs`, and names such as `Product Code` or `Order Number` are listed only if they're in a relationship.
- **Some dates are still listed.** The date table's own date appears if its name has a key word, such as `DateKey`, or if the model file doesn't give its data type. Leave it visible if it's the date people use.
- **Text columns left out of the schema aren't indexed.** Copilot can't look up their values, so a question that names one order ID may fail.
- **Relationships keep working.** Copilot can still answer a question that crosses a relationship when its key is left out.
- **The schema doesn't cover everything.** When Copilot creates a report page, searches for data or writes a DAX query, it works from the whole model.
- **It isn't security.** Hidden columns can still be queried. Use object-level security to protect one.
- **Another rule may list the same column.** [Hide foreign keys](hide-foreign-keys.md) covers the "many" side of relationships. It ignores the AI data schema, so only hiding the column in the model clears both.
- **Relationships to automatic date tables don't count.** Power BI makes those tables when **Auto date/time** is on.

## Related rules

- [Hide foreign keys](hide-foreign-keys.md)
- [Identifier columns that will be summed](ai-summarized-identifiers.md)
- [No AI data schema](ai-no-schema.md)
- [Visible sort-order helper columns](ai-visible-sort-helpers.md)

## Links

- [Prepare your data for AI: AI data schemas](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-data-schema)
- [Prepare your data for AI: verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
- [Prepare your data for AI: FAQ](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-faq)
- [Optimize your semantic model for Copilot](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
