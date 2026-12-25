# Measures should not be direct references of other measures

A measure only returns another measure. The model now has two names for one number, and people have to work out if they differ.

## What it checks

Measures whose whole formula is one reference to another measure in the model:

```dax
Revenue = [Total Sales]
```

These count as the same thing: `([Total Sales])`, `Sales[Total Sales]` and `CALCULATE([Total Sales])` with no filters. Comments, spacing and letter case don't matter, and the two measures can be in different tables. Hidden measures are checked too.

The finding names the measure that does the pointing (`Revenue`) and its table. The note names the measure it points at: "shows Total Sales".

## Why it matters

The numbers are right, and removing the copy won't make a report noticeably faster. The cost is to people:

- **Two names for one number.** Someone building a report sees `Revenue` and `Total Sales` and can't tell from the names that they're equal. Two reports can show the same figure under different names, and somebody will ask why.
- **They can drift apart.** If someone later edits `Revenue` to leave out returns, every visual that used it as another name for `Total Sales` changes.
- **More to maintain.** Each copy has its own format string, description and display folder to keep the same.

It's a tidiness problem. Fix it when you're working on the model, not as an emergency.

## Example

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Sales Amount])
		formatString: #,0

	measure Revenue = [Total Sales]
		formatString: #,0

	measure 'Revenue per Order' = DIVIDE([Revenue], DISTINCTCOUNT(Sales[Order Number]))
		formatString: #,0.00
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Sales Amount])
		formatString: #,0

	measure 'Revenue per Order' = DIVIDE([Total Sales], DISTINCTCOUNT(Sales[Order Number]))
		formatString: #,0.00
```

`Revenue` is gone, and the measure that used it now uses `Total Sales`. The results are the same.

## How to fix it

**Deleting a measure breaks every visual and formula that still uses it**, including those in other reports connected to the same semantic model. Move them first and delete last.

1. Decide which name to keep. Usually it's the one with the real formula. If most reports use the other one, copy the real formula into it and remove the original instead: every step below then works the other way round.
2. Find what uses the measure you're removing. TrailsBI's Lineage view lists the visuals and measures. For a published model, impact analysis in the Power BI service lists the connected reports, but not which of them use this measure. Include those reports' projects in the Lineage run, or open them and check.
3. Change the formulas that refer to it, so they use the measure you keep. If a field parameter lists the old measure, change its `NAMEOF` too.
4. In each visual, add the measure you keep and remove the other. If the visual should still say "Revenue", right-click the field in the visual's field list and select **Rename for this visual**. Then check the sorting, conditional formatting and filters that used the old measure.
5. If the two had different formats, select the visual and set the format in the **Format** pane, under **General** > **Data format**.
6. In the **Data** pane, right-click the old measure and select **Delete from model**.

In a PBIP project you can do steps 3 and 6 in the table's `.tmdl` file, under `definition/tables`: change the references, then delete the `measure` block with its properties and any `///` description above it. Save in Desktop before you start, and select **Apply external changes** there afterwards (August 2026 release or later). It discards anything you haven't saved in Desktop.

To check the result, run `trailsbi diff` on the old and new versions. It lists visuals and measures that still point at the deleted one. It only sees the projects you give it, and it doesn't check which fields bookmarks use, so try those yourself.

## When to leave it

- **Reports you can't change use the old name.** Keeping `Revenue = [Total Sales]` after a rename keeps them working. Hide the old measure so new reports don't pick it up, say in its description what replaces it, and delete it when the last report has moved. If a verified answer for Copilot uses the old measure, set it up again with the new one first: verified answers don't work with hidden fields.
- **The two names are expected to differ later.** If `Budget` is `[Forecast]` only until the real budget arrives, the reference is a placeholder. Say so in the description.
- **Two teams need their own name in the field list**, and renaming in each visual isn't practical. Give both measures a description that says they're the same.

The finding stays in these cases, also when the measure is hidden.

## Good to know

- Calculation items can treat the two measures differently. `SELECTEDMEASURENAME()` returns the name of the measure in context, so an item that tests for `"Revenue"` stops matching when the visual uses `Total Sales`. Look for the old name in your calculation items, inside quotes and in `ISSELECTEDMEASURE`, before you delete it.
- In a chain, such as `Turnover = [Revenue]` and `Revenue = [Total Sales]`, both `Turnover` and `Revenue` are reported. The note for `Turnover` says "shows Revenue", the next step in the chain and not the end of it. Point everything at `Total Sales`, then delete both.
- The rule doesn't work out what a formula returns. It misses `[Total Sales] + 0` and `VAR Result = [Total Sales] RETURN Result`, which are copies too. `CALCULATE([Total Sales], ALL(Sales))` isn't reported, because the filter can change the result.
- Only measures are checked. A calculated column or calculation item that contains only a measure reference isn't reported.
- If two measures point at the same third one with the same formula, they're also reported by [No two measures should have the same definition](avoid-duplicate-measures.md). Removing both copies clears both findings.

## Related rules

- [No two measures should have the same definition](avoid-duplicate-measures.md)
- [Remove unnecessary measures](unnecessary-measures.md)
- [Measures not used in the report](measures-not-used-in-reports.md)

## Links

- [Semantic model impact analysis](https://learn.microsoft.com/power-bi/collaborate-share/service-dataset-impact-analysis)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
- [Use custom format strings in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-custom-format-strings)
- [SELECTEDMEASURENAME function (DAX)](https://learn.microsoft.com/dax/selectedmeasurename-function-dax)
