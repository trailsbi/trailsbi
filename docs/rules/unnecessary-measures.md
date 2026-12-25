# Remove unnecessary measures

A hidden measure that no formula in the model refers to is often a leftover. Check that no report uses it, then delete it.

## What it checks

Measures that meet both conditions:

- The measure is hidden, or its table is.
- No DAX refers to it. TrailsBI looks in other measures, calculated columns and tables, calculation items, role filters, DAX functions, format strings, detail rows, other measures' KPIs, and the measures inside reports read with the model.

The finding names the measure and its table. It has no note.

**The rule doesn't look at visuals.** A hidden measure that colors a table or feeds a card is listed too, if no DAX refers to it. Read a finding as "check this one", not as "safe to delete".

## Why it matters

This is about upkeep, not speed. A measure stores no data, so deleting one doesn't make the model noticeably smaller or its refresh faster.

What a leftover costs is people's time. Someone who edits the model has to work out what `Margin Old` is for, and whether it still has to be right. It turns up in searches, and it can stand in the way of other cleanup: a column that only this measure uses looks needed until the measure is gone.

Hidden leftovers are easy to miss, because Excel and the Power BI service don't list hidden measures.

## Example

`Margin Old` was a step towards `Margin %`. The final formula no longer uses it.

Before:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	measure 'Total Cost' = SUM(Sales[Cost Amount])
		isHidden

	measure 'Margin Old' = [Net Sales] - [Total Cost]
		isHidden

	measure 'Margin %' = DIVIDE([Net Sales] - [Total Cost], [Net Sales])
```

After:

```tmdl
table Sales

	measure 'Net Sales' = SUM(Sales[Net Amount])

	measure 'Total Cost' = SUM(Sales[Cost Amount])
		isHidden

	measure 'Margin %' = DIVIDE([Net Sales] - [Total Cost], [Net Sales])
```

`Margin Old` is gone. `Total Cost` is hidden too, but `Margin %` uses it, so it was never reported.

## How to fix it

**Deleting a measure breaks every visual, filter and formatting rule that uses it, in every report on the model.** Keep a copy of the project, or commit it to Git, before you start.

1. Find the measure in TrailsBI's Lineage view. If it leads to a visual or a page, it's in use: keep it.
2. If it leads nowhere, see whether [Measures not used in the report](measures-not-used-in-reports.md) lists it as well. A measure on both lists has no use in the model or in the reports TrailsBI read.
3. Check the reports TrailsBI didn't read. In the Power BI service, open the impact analysis of the semantic model to see which reports and dashboards are connected to it. You need write permission on the model, and items you have no access to appear as **Limited access**. It shows reports, not measures, so read those reports' projects with TrailsBI too, or ask their owners. Ask about Excel workbooks, paginated reports and saved queries as well.
4. In Power BI Desktop, find the measure in the **Data** pane. If you don't see it, turn on **View hidden** in the pane's context menu.
5. Right-click the measure and select **Delete from model**. Save the project.
6. Compare the earlier copy with the new version using `trailsbi diff`. It should list the measure as removed and nothing as broken by the change.
7. Run TrailsBI again. If the deleted measure used other hidden measures, those may be listed now. Check them the same way.

In a PBIP project you can delete the measure from the table's `.tmdl` file in `definition/tables` instead. Remove the whole block: the `measure` line, its formula, its properties, and the `///` description above it. Also remove its entries in `definition/perspectives` and `definition/cultures`, if there are any. Save your work in Desktop first. If the project is open there, select **Apply external changes** when the banner appears.

If you find that people do need the measure, show it: clear **Is hidden** in the **Properties** pane of **Model view**, or remove `isHidden` from the TMDL. If the whole table is hidden, show the table and hide the columns people don't need.

Be careful with moving the measure to another table. Reports store the table's name with the measure, so visuals in other reports that use it stop working. An edit in the `.tmdl` files breaks the visuals in the project's own report too.

## When to leave it

- **A visual uses it.** Measures for colors, dynamic titles and visual filters are often hidden so that they don't clutter the field list. That's a good reason to hide them, and they'll stay on this list.
- **Another report, an Excel workbook, a paginated report or a query uses it**, and TrailsBI didn't read that one.
- **You keep it for checking numbers**, such as a row count you compare with the source. Say so in its description, so that the next person doesn't have to ask.

## Good to know

- **Chains show up one end at a time.** If hidden measure B uses hidden measure A and nothing uses B, only B is listed. A follows once B is gone. If B is visible, neither is listed, even if nobody needs B.
- **Visible measures are never listed here**, even if nothing uses them. [Measures not used in the report](measures-not-used-in-reports.md) covers both visible and hidden ones, and it does look at visuals.
- **A perspective isn't a use.** A hidden measure that is in a perspective is still listed.
- **Names inside text don't count.** `"[Margin Old]"` in quotes, or a formula that is commented out, isn't a reference.
- **Showing a measure clears the finding, but doesn't settle the question.** Do it only if people should use the measure.

## Related rules

- [Measures not used in the report](measures-not-used-in-reports.md)
- [Remove unnecessary columns](unnecessary-columns.md)
- [No two measures should have the same definition](avoid-duplicate-measures.md)
- [Fields missing from the semantic model](missing-fields.md)

## Links

- [Create measures for data analysis in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-measures)
- [Semantic model impact analysis](https://learn.microsoft.com/power-bi/collaborate-share/service-dataset-impact-analysis)
- [Use quick measures, with how to delete a measure](https://learn.microsoft.com/power-bi/transform-model/desktop-quick-measures)
- [Power BI Desktop project semantic model folder](https://learn.microsoft.com/power-bi/developer/projects/projects-dataset)
