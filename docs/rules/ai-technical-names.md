# Technical names on visible objects

A table, column, measure or hierarchy that people can see is named like code. Copilot and report authors have to guess what it means.

## What it checks

The names of tables, columns, measures and hierarchies. Each finding gives the kind of object, its name and, for anything but a table, its table. The note says which pattern matched. Only the first match in this order is given:

| Note | When | Examples |
|---|---|---|
| **snake_case** | There is an underscore anywhere in the name | `net_amount`, `Net_Amount` |
| **technical prefix** | The name starts with `dim`, `fact`, `fct`, `tbl`, `vw`, `stg` or `lkp`, in any letter case, and a capital or a space follows. `ref` counts only before a capital. A name all in capitals isn't matched here | `DimProduct`, `Fact Sales` |
| **CamelCase** | There is no space, and a small letter is followed by a capital | `NetAmount`, `ProductID` |
| **ALL CAPS** | Every word of four letters or more is in capitals | `NET SALES`, `PRODUCTKEY` |

These aren't checked:

- objects hidden in the model, and everything in a hidden table
- objects set to `Hidden` in the AI data schema (`Copilot/schema.json`)
- the tables Power BI adds for **Auto date/time**
- the levels of a hierarchy, and calculation items

Well-known terms pass when they are the whole name, such as `EBITDA`, `IBAN`, `YoY` and `LinkedIn`. So do words in capitals of up to three letters, such as `SKU`.

## Why it matters

Copilot matches the words in a question to the names in your model. "Net sales by product" is close to `Net Sales` and `Product Name`. It's further from `fct_sls_net` and `prod_nm`. The less a name says, the more Copilot has to guess, and a wrong guess can still give an answer that looks right. Microsoft's guidance is to use names that explain themselves, and it gives `CustNo` to `Customer Number` as an example.

People gain too. The name is what they see in the **Data** pane, and by default in the headers and titles of visuals.

How much it matters depends on the name. `ProductName` is easy to read, for a person and for a language model. `FCT_SLS_AMT` isn't. Start with the names you'd have to explain to a new colleague. The numbers, refresh and model size don't change.

## Example

Before, five findings: two tables, two columns and a measure.

```tmdl
table FactSales

	measure TOTAL_SALES = SUM(FactSales[net_amount])
		formatString: #,##0

	column net_amount
		dataType: decimal
		summarizeBy: sum
		sourceColumn: net_amount

table DimProduct

	column ProductName
		dataType: string
		summarizeBy: none
		sourceColumn: ProductName
```

After, none:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Net Amount])
		formatString: #,##0

	column 'Net Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: net_amount

table Product

	column 'Product Name'
		dataType: string
		summarizeBy: none
		sourceColumn: ProductName
```

The names are now words, and the formula uses them. `sourceColumn` stays the same, because it has to match the column that the query returns. The rule doesn't check it.

## How to fix it

**Renaming can break reports.** Reports in other files that use this model keep asking for the old name. So does anything else that queries the model by name. Before you start, open TrailsBI's Lineage view to see what uses each object, and list the other reports connected to the model.

First decide what each object needs:

- **People use it**: rename it to the term the business uses, with spaces between the words.
- **Nobody needs to see it**, such as a key or a staging table: hide it instead. That clears the finding without a rename. Visuals and measures that use it keep working, but a verified answer that uses a hidden field stops working.

### In Power BI Desktop

This is the safest way for a few names.

1. In the **Data** pane, right-click the table, column, measure or hierarchy and select **Rename**. To hide it instead, select **Hide**, or **Hide in report view** in **Report view**.
2. Type the new name and press Enter. Spell out abbreviations at the same time, so you rename once: `net_amt` becomes `Net Amount`, not `Net Amt`.
3. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report.
4. If the model has **Prep data for AI** settings, open them from the **Home** ribbon. Correct old names in the AI instructions, check that the right fields are still selected under **Simplify data schema**, and test the verified answers that use the field.
5. Publish, then open the other reports connected to the model and replace the field where a visual is broken.

### In TMDL view

This is quicker for many names, for example a `Dim` prefix on every table. It changes the model and not the report, and Microsoft warns that visuals using a renamed field may break.

1. Save a copy of the project, or commit it.
2. Open **TMDL view** and script the parent of what you rename: the table for a column, measure or hierarchy, the whole semantic model for a table.
3. Press Ctrl+F and use find and replace. Go through the matches one at a time. **Replace All** can also change `sourceColumn` and the Power Query code, and those must keep the names the source uses.
4. Put single quotes around a name with a space: `column 'Net Amount'`. In DAX, a table name with a space needs them too.
5. Select **Preview** to see the changes, then **Apply**.
6. Check the measures, then every report page that uses the fields.

### In the project's files

You can also edit the `.tmdl` files under `definition`. A text edit changes only what you edit, so correct every reference as well: formulas, relationships, `sortByColumn`, hierarchy levels, perspectives, translations, role filters, `Copilot/schema.json` and the visuals in the report's files. For a table, also correct its `ref table` line in `model.tmdl`.

Save the project in Desktop before you start. Afterwards, select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

### Check the result

Run TrailsBI again: the findings should be gone, and the Health view shouldn't list new missing fields. `trailsbi diff` compares the versions before and after, so you can see that only the names and their references changed.

## When to leave it

- **The name is right as it is.** The rule knows only some brands and terms. `OneDrive`, `PostgreSQL` and `NATO` match a pattern but are what people say.
- **The prefix is a real word.** `Fact Check` is reported as **technical prefix**, because `Fact` and a space look like a table prefix.
- **Many reports outside your control use the name**, and it's readable, like `ProductName`. Broken reports cost more than the finding. A description can tell Copilot what the field means without a rename.
- **Only developers use the model**, and nobody asks it questions through Copilot or a data agent.

## Good to know

- **Words that only start like a prefix are fine.** `Factory`, `Refund Amount`, `Reference` and `Dimension` aren't reported.
- **A known term inside a longer name doesn't help.** `YoY` passes, but `SalesYoY` is **CamelCase** and `TOTAL EBITDA` is **ALL CAPS**. `Sales YoY` and `Total EBITDA` pass.
- **Microsoft's own page isn't consistent.** Its Copilot guidance uses `FactSales` and `DimProduct` as examples of clear table names, next to its advice to rename `ProdID`. A prefix on a table is a smaller problem than an unclear column or measure.
- **Some technical names pass.** `salesamount`, `dimproduct`, `SalesAmount LY` (it has a space) and `GMV` (three letters) aren't reported.
- **Abbreviations have their own rule.** `Net Amt` passes here, and [Abbreviations in visible names](ai-abbreviations.md) reports it. A name such as `cust_no` can be in both.
- **Hiding a table hides all its fields and hierarchies from this rule**, whatever their own settings are. In the AI data schema it works the same way.

## Related rules

- [Abbreviations in visible names](ai-abbreviations.md)
- [Visible key and ID columns](ai-visible-keys.md)
- [No AI data schema](ai-no-schema.md)
- [Same column name in several tables](ai-duplicate-column-names.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Separate reports from models in Power BI Desktop](https://learn.microsoft.com/power-bi/guidance/report-separate-from-model)
- [Prepare your data for AI: verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
