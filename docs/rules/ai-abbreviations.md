# Abbreviations in visible names

A visible table, column, measure or hierarchy has a shortened word in its name, such as Amt. Copilot, and people new to the model, have to guess what it means.

## What it checks

The names of visible tables, columns, measures and hierarchies. A name is reported if one of its words is on this list, in any letter case:

| Kind | Words |
|---|---|
| Amounts and numbers | amt, qty, num, nbr, no, cnt, pct, avg, tot, bal, val, prc, disc, rev, exp |
| Dates | dt, yr, mth, mo, wk |
| Business terms | cust, prod, cat, subcat, acct, dept, loc, addr, inv, ord, trx, txn, curr, ccy |
| Technical | desc, cd, nm, grp, dim, fct |

Spaces, digits and signs separate words, and so does a capital after a small letter. `Cust_Nm`, `Qty1`, `Avg. Price`, `CustName` and `OrderNo` are all reported.

`No`, `Cat` and `Disc` are also ordinary words, so they count only as the last word of the name. `Order No` is reported, `No Sales Days` isn't.

Hidden fields, everything in a hidden table, and fields set to `Hidden` in the AI data schema (`Copilot/schema.json`) are left out. So are automatic date tables.

Each finding names the object, and its table if it has one. The note lists the words that were found: `Avg, Disc` for a measure called `Avg Disc %`.

## Why it matters

Copilot relies on names to match a question to a field. Some short forms are easy to guess, such as `Qty`. Others have several meanings: `Disc` can be discount or discontinued, `Rev` revenue or revision, `Inv` invoice or inventory, `Exp` expense or expiry. If Copilot guesses wrong, it can answer with the wrong field, or not find the right one.

People have the same problem. Names appear in the **Data** pane and, by default, in column headers, axis titles and tooltips.

It's a small issue: the finding is information, not a warning. Your numbers, speed, size and refresh don't change. Start with the ambiguous words, and with the fields people ask about most.

## Example

Before:

```tmdl
table Sales

	measure 'Avg Disc %' = DIVIDE(SUM(Sales[Disc Amt]), SUM(Sales[Gross Amt]))
		formatString: #,0.0%

	column 'Disc Amt'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: DISC_AMT

	column 'Gross Amt'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: GROSS_AMT

	column 'Ord Dt'
		dataType: dateTime
		summarizeBy: none
		sourceColumn: ORD_DT
```

After:

```tmdl
table Sales

	measure 'Discount %' = DIVIDE(SUM(Sales[Discount Amount]), SUM(Sales[Gross Amount]))
		formatString: #,0.0%

	column 'Discount Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: DISC_AMT

	column 'Gross Amount'
		dataType: decimal
		summarizeBy: sum
		sourceColumn: GROSS_AMT

	column 'Order Date'
		dataType: dateTime
		summarizeBy: none
		sourceColumn: ORD_DT
```

Before, all four names are reported. After, none are. Every name is written out, and the formula uses the new names. The measure also lost its `Avg`: it divides one total by another, so it was never an average of the discounts. `sourceColumn` stays as it is, because it has to match the column that the query returns.

## How to fix it

**This is a rename, so it can break reports.** Reports in other files that use this model keep asking for the old name. Before you start, open TrailsBI's Lineage view to see what uses the field, and list the other reports connected to the model.

First decide on the full names. If you aren't sure what an abbreviation stands for, look at the formula or the source, or ask the person who owns the data. A wrong full name is worse than a short one.

### In Power BI Desktop

1. In the **Data** pane, right-click the table, column, measure or hierarchy and select **Rename**.
2. Type the full name and press Enter. Check that no other field has nearly the same name.
3. Check the measures and visuals that use it. Desktop normally updates the formulas in the model and the visuals in the open report.
4. Select **Prep data for AI** on the **Home** ribbon. Under **Add AI instructions**, replace the old name if your instructions use it. Under **Simplify data schema**, check that the field is still selected or cleared as you want.
5. If the model has verified answers that use the field, try their trigger phrases in the **Copilot** pane. Close and reopen the pane first.
6. Publish. If you changed anything under **Prep data for AI**, refresh the model in the service too, so that Copilot there gets the change.
7. Open the other reports connected to the model and replace the field where a visual is broken.

### In TMDL

For many names at once, use **TMDL view**. Script the parent of what you rename: the table for its columns, measures and hierarchies, the whole model for a table. Change the names, select **Preview**, then **Apply**. Microsoft warns that visuals using a field renamed this way may break, so check the report pages afterwards, and the formulas in other tables that use the old name.

You can also edit the `.tmdl` files under `definition/tables`. A text edit changes only what you edit, so search the whole project for the old name. Correct it in formulas, relationships, `sortByColumn`, hierarchy levels, perspectives, translations, role filters, the `Copilot` folder and the report's files. Leave `sourceColumn` alone. For a table, also correct its `ref table` line in `model.tmdl`.

Save the project in Desktop before you edit. Afterwards, save the files and select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

### Check the result

Run TrailsBI again: the finding should be gone. `trailsbi diff` compares the versions before and after, and shows the renames and what they broke in the reports it reads.

### If you can't rename

Explain the abbreviation to Copilot instead. The finding stays, but the guess is gone:

- **In the field's description**, for example "Discount amount in euros, before tax." Put the meaning first, because Copilot uses only the first 200 characters.
- **In the AI instructions**, for a word used across the model: "In field names, Disc means discount and Inv means invoice." Instructions are guidance, so Copilot may not always follow them.

If nobody needs to see the field, hide it. First check that no verified answer uses it: verified answers don't work with hidden fields.

## When to leave it

- **The word isn't an abbreviation**, as in `Rear Brake Disc`, or `Mo` when it's a person's name.
- **The short form is what everyone in the company says**, and it has one meaning. Explain it in the description.
- **Many reports outside your control use the name.** Add a description now, and rename when you next change those reports.
- **Nobody uses Copilot or a data agent with the model**, and its readers know the terms.

## Good to know

- **It's a fixed list.** Your own short forms, such as `Mgr` or `SLA`, aren't reported, and neither are plurals such as `Amts`. Look through the visible names yourself too.
- **`No`, `Cat` and `Disc` are missed earlier in a name.** `Disc Amt` is reported for `Amt` only, and `Disc Amount` isn't reported at all. Write out `Disc` there too.
- **Joined words need a capital between them.** `CustName` is reported, `custname` and `CUSTNAME` aren't.
- **A name can be in two rules.** [Technical names on visible objects](ai-technical-names.md) also reports `CustName`, as CamelCase, and `Cust_Nm`, as snake_case. A name such as `Customer Name` clears both.
- **Common acronyms pass**, because they aren't on the list: YTD, KPI, SKU, VAT, USD, ID and so on.
- **Some names aren't checked**: hierarchy levels, calculation items, and the names of roles and perspectives. If you rename a column, look at the levels made from it: a level has a name of its own.
- **A label in a visual isn't a fix.** **Rename for this visual** changes only what that visual shows. The model, and so Copilot, keeps the old name.

## Related rules

- [Technical names on visible objects](ai-technical-names.md)
- [Same column name in several tables](ai-duplicate-column-names.md)
- [Visible measures with no description](ai-measure-no-description.md)
- [AI instructions refer to fields that don't exist](ai-instructions-unknown-fields.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Prepare your data for AI: AI instructions](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-instructions)
- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
