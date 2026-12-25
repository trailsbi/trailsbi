# No two measures should have the same definition

Two or more measures have the same DAX. They give the same number today, but the next change to one of them can leave the others behind.

## What it checks

The DAX of every measure in the semantic model, compared with every other measure in any table. Spaces, line breaks, comments, and upper or lower case don't count, so `SUM(Sales[Net Amount])` and `sum( Sales[Net Amount] ) // net` are the same. Text in quotes has to match exactly: `"New York"`, `"NewYork"` and `"new york"` are three different texts.

Every measure in a matching group gets its own finding, so two duplicates give two findings. The finding names the measure and its table. The note, such as `same as Revenue`, lists the others.

Only the DAX is compared. Format, description, display folder and whether the measure is hidden make no difference.

## Why it matters

Nothing is wrong with the numbers yet. The risk is the next edit. Someone excludes returns from `Total Sales` and doesn't know about `Revenue`. From then on, two reports show different numbers for what readers think is the same thing.

Until then, the cost is doubt: people building reports see two names and have to ask what the difference is. Measures don't store data, so removing one won't make the model noticeably smaller, or refresh faster.

Sometimes the finding points at a real error. If `Sales LY` has the same DAX as `Total Sales`, someone probably copied the measure and never changed the formula. That one is worth fixing today.

## Example

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Net Amount])
		formatString: #,0

	measure Revenue = SUM( Sales[Net Amount] )
		formatString: #,0.00

	measure 'Total Cost' = SUM(Sales[Cost])
		formatString: #,0

	measure 'Margin %' = DIVIDE([Revenue] - [Total Cost], [Revenue])
		formatString: 0.0%
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Net Amount])
		formatString: #,0

	measure 'Total Cost' = SUM(Sales[Cost])
		formatString: #,0

	measure 'Margin %' = DIVIDE([Total Sales] - [Total Cost], [Total Sales])
		formatString: 0.0%
```

`Revenue` is gone, and `Margin %` uses `Total Sales` instead. The result is the same.

## How to fix it

**First ask whether the measures were meant to be the same.** Read the names and descriptions. If one should calculate something else, correct its DAX and you're done. Visuals that use it will then show different numbers, so tell the people who read them.

If they are true duplicates, keep one and remove the others. **Deleting a measure breaks every visual and formula that still uses it, so move those over first.** That includes reports in other files that connect to this model, and Excel workbooks.

1. Choose the measure to keep: usually the one with the clearest name, or the one used in the most places.
2. In TrailsBI's Lineage view, open each measure you want to remove, and note the visuals and measures that use it.
3. In Power BI Desktop, select each measure that refers to the duplicate and change the name in the formula bar, for example `[Revenue]` to `[Total Sales]`. Do the same in calculated columns, calculation items, field parameters and role filters that name it.
4. In each visual that uses the duplicate, drag the measure you keep from the **Data** pane to the same place and remove the old one. Look in the **Filters** pane, sort order, tooltips and conditional formatting too. A custom name, number format or conditional formatting set for the old field may have to be set again. Without one, the visual now shows the number format of the measure you keep.
5. If the duplicate had a description, a format or a display folder worth keeping, copy it to the measure you keep.
6. Run TrailsBI again and check that nothing uses the duplicate. Then right-click it in the **Data** pane and select **Delete from model**.
7. Compare with the version from before: `trailsbi diff old new`. Nothing should be listed as broken by this change. Open the changed visuals and check that the numbers are the same.

### In the project's files

With a PBIP project, first save in Desktop. Then, in the `.tmdl` files under `definition/tables`, replace references to the duplicate and delete its `measure` block, with its properties and the `///` description above it.

If the report is in the PBIR format, you can also swap the measure in its files, which is quicker when many visuals use it. Each use names the table and the measure:

```json
{
  "field": {
    "Measure": {
      "Expression": { "SourceRef": { "Entity": "Sales" } },
      "Property": "Revenue"
    }
  },
  "queryRef": "Sales.Revenue"
}
```

Change `Property` and `queryRef`, and `Entity` too if the measure you keep is in another table. The same names can appear in sorting, filters, formatting and bookmarks, so search the whole report folder. If a visual already shows both measures, remove the duplicate there in Desktop instead. Keep a copy or a commit to go back to.

If the project is still open in Desktop, select **Apply external changes** in the banner that appears after you save the files. It discards anything you changed in Desktop and didn't save. Versions before August 2026 have no banner: close the project before you edit, and open it again after.

### If you can't change every report

Hide the duplicate instead of deleting it: reports that use it keep working, and new ones are less likely to pick it up. Say in its description which measure to use. Check first that no Copilot verified answer uses it, because those stop working with hidden fields. The finding stays until the measure is deleted.

## When to leave it

- **The measures are expected to become different.** Budget and forecast may share a formula until the forecast data arrives. Write that in the descriptions.
- **They are placeholders.** Measures that return `BLANK()` or `0`, used as headings in a matrix or as empty rows, match each other but aren't competing definitions.
- **A calculation group treats them differently.** A calculation item can test which measure it's working on, with `ISSELECTEDMEASURE` or `SELECTEDMEASURENAME`. Two measures with the same DAX can then show different results on purpose.
- **Reports you don't control use both names.** An extra measure can cost less than breaking them.

A different name or number format alone is usually not a reason. You can set both in the visual: right-click the field in the **Visualizations** pane and select **Rename for this visual**, and set the format in the **Format** pane, under **General** > **Data format**.

## Good to know

- **Pointing one measure at the other isn't a full fix.** If `Revenue` becomes `= [Total Sales]`, the two can't drift apart and this finding goes away. You get [Measures should not be direct references of other measures](measures-should-not-be-direct-references-of-other-measures.md) instead. It's still a fair choice when both names have to stay.
- **What it misses.** `[Total Sales]` and `Sales[Total Sales]`, `Sales[Cost]` and `'Sales'[Cost]`, or the same formula with extra parentheses, count as different. So do two formulas that reach the same result in different ways.
- **Text that differs only in case.** Measures that filter on `"Bikes"` and on `"bikes"` aren't reported, though DAX normally treats the two as equal.
- **Only the model is read.** Measures defined in a report aren't compared with the model's or with each other here.
- **Lineage only sees what you give it.** Reports in other workspaces and Excel files that use the model aren't in the project. Ask around, or put those reports in the folder TrailsBI reads, before you delete.

## Related rules

- [Measures should not be direct references of other measures](measures-should-not-be-direct-references-of-other-measures.md)
- [Measures not used in the report](measures-not-used-in-reports.md)
- [The same report measure in several reports](ws-repeated-report-measures.md)
- [Fields missing from the semantic model](missing-fields.md)

## Links

- [Measures in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-measures)
- [Power BI Desktop project report folder](https://learn.microsoft.com/power-bi/developer/projects/projects-report)
- [Use custom format strings in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-custom-format-strings)
- [ISSELECTEDMEASURE function (DAX)](https://learn.microsoft.com/dax/isselectedmeasure-function-dax)
