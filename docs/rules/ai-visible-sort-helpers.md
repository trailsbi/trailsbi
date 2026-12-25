# Visible sort-order helper columns

A column that puts another column in order, such as Month Number, is offered to Copilot next to the one people ask about.

## What it checks

TrailsBI reports a column when all of these are true:

- another column in the same table is sorted by it (**Sort by column** in Desktop, `sortByColumn` in TMDL)
- it's visible: neither the column nor its table is hidden in the model or set to `Hidden` in the AI data schema (`Copilot/schema.json`)
- its data type isn't date/time: people do ask about dates, so a `Month Start` date that sorts `Month` isn't listed

The finding names the column that does the sorting, not the one that is sorted. `Month Number` is listed, `Month` isn't. There is no note. To see which column it sorts, look for its name after `sortByColumn` in the table's `.tmdl` file.

The rule doesn't check whether sorting is the column's only job. A column that people also use in reports gets the same finding.

## Why it matters

`Month` and `Month Number` describe the same thing. When someone asks for sales by month, Copilot has two fields that fit, and the wrong one gives an answer with 1, 2, 3 instead of January, February, March. If the number is also set to be summed, a total of month numbers is possible too, and it means nothing.

People who build reports have the same choice in the **Data** pane, so a shorter list helps them as well.

The effect is modest. One visible sort column rarely causes trouble. A date table with five of them, for months, quarters, weekdays and fiscal periods, is worth cleaning up. Hiding them doesn't change model size or refresh. If nobody uses AI with this model, it's only tidiness.

## Example

**Before:** `Month` is sorted by `Month Number`, and both are visible.

```tmdl
table Date

	column Month
		dataType: string
		summarizeBy: none
		sourceColumn: Month
		sortByColumn: 'Month Number'

	column 'Month Number'
		dataType: int64
		summarizeBy: none
		sourceColumn: MonthNumber
```

**After:** `Month Number` is hidden. `Month` still sorts from January to December.

```tmdl
table Date

	column Month
		dataType: string
		summarizeBy: none
		sourceColumn: Month
		sortByColumn: 'Month Number'

	column 'Month Number'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: MonthNumber
```

Only the `isHidden` line is new.

## How to fix it

Hide the column, don't delete it. The sort needs it. Visuals and measures that use a hidden column keep working.

**Check verified answers first.** Copilot stops returning a verified answer if a field it uses, also in a filter, is hidden in the model. If one uses the sort column, you can't swap the field in the saved answer. Change the visual to the column people read, such as `Month`, then delete the verified answer and set it up again from that visual.

1. Look up the column in TrailsBI's Lineage view. If visuals or slicers show it, decide whether people need it there. If they do, see [When to leave it](#when-to-leave-it).
2. In Power BI Desktop, open **Model view** and select the column. In the **Properties** pane, turn on **Is hidden**. You can hold **Ctrl** to select several columns and hide them together. In **Report view**, you can right-click the column in the **Data** pane and select **Hide** instead.
3. Look at a visual that uses the sorted column. The order should be the same as before.
4. If the model has verified answers that show the sorted column, ask Copilot one of their trigger phrases and check that the answer still comes back.
5. Run TrailsBI again. The finding should be gone, and `trailsbi diff` against the earlier version should list the column's visibility as the only change to the model.

### In TMDL

Add `isHidden` under the column, in **TMDL view** or in `definition/tables/<table>.tmdl` of a PBIP project:

```tmdl
		isHidden
```

In **TMDL view**, select **Apply**. If you edit the file, save your work in Desktop first, then select **Apply external changes** there afterwards. It discards anything you haven't saved. Versions before August 2026 need the project closed and opened again.

### Hide it from Copilot only

If report authors need the column but Copilot doesn't, leave it visible in the model and take it out of the AI data schema:

1. On the **Home** ribbon, select **Prep data for AI**, then **Simplify data schema**.
2. Clear the sort column, and keep the column it sorts.
3. Select **Apply**, then close and reopen the Copilot pane.

This clears the finding too. Keep any column that a verified answer filters by.

## When to leave it

- **The column means something by itself.** If products are sorted by `List Price`, for example, people may well ask about the price. Hiding it would take away a useful field.
- **People say the number.** Users who ask for "week 14" or "period 3" may need `Week Number` or `Fiscal Period Number`. Keep it visible, and set its **Summarization** to **Don't summarize**.
- **Nobody uses AI with the model**, and its report authors don't mind the extra column.

## Good to know

- **Sorting by a column inside a DAX formula isn't seen.** Only the sort-by setting counts. A rank column that only a measure uses isn't listed here.
- **A sort number that isn't set as a sort isn't listed.** If `Month Number` is visible and `Month` has no sort-by column, this rule is silent. The rule on month columns finds that case.
- **The sorted column can be hidden.** If both should be hidden and only `Month` is, `Month Number` is still listed.
- **A date column can still be listed** when its data type isn't written in the model file, as can happen with a calculated column. If people ask about that date, leave it visible.
- **Calculation groups can be listed.** Their name column is normally sorted by `Ordinal`. If `Ordinal` is visible, hide it the same way.
- **One column can have two findings.** A sort column that is in a relationship, or whose name has "ID" as a word or ends in "Key" or "SK", is also listed as a visible key. Hiding it clears both.
- **Leave `isAvailableInMdx` alone.** Don't turn it off for a column that sorts another one, even when it's hidden. TrailsBI reports that as a separate problem.
- **Hiding isn't security.** Authors with a live connection in Desktop can choose to show hidden fields. Some Copilot features, such as DAX query generation, also ignore the AI data schema and work from the whole model.

## Related rules

- [Month (as a string) must be sorted](month-as-a-string-must-be-sorted.md)
- [Visible key and ID columns](ai-visible-keys.md)
- [No AI data schema](ai-no-schema.md)
- [Do not summarize numeric columns](numeric-column-summarize-by.md)

## Links

- [Sort one column by another column in Power BI](https://learn.microsoft.com/power-bi/create-reports/desktop-sort-by-column)
- [Create DAX calculations in semantic models (Microsoft lab that sorts by a column, then hides it)](https://microsoftlearning.github.io/PL-300-Microsoft-Power-BI-Data-Analyst/Instructions/Labs/04-create-dax-calculations.html)
- [Prepare your data for AI: AI data schemas](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-data-schema)
- [Prepare your data for AI: verified answers](https://learn.microsoft.com/power-bi/create-reports/copilot-prepare-data-ai-verified-answers)
