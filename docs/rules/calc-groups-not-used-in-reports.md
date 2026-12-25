# Calculation groups not used in the report

No visual, slicer or filter uses this calculation group, so readers can't apply its items. Put it to work, or delete it if no other report needs it.

## What it checks

TrailsBI follows every visual and every visual, page and report filter back to the fields it needs. It lists the calculation groups that none of them reach. Each finding names the group. There is no note.

A group counts as used when:

- one of its columns is in a visual, a slicer or a filter
- a measure that a visual or filter uses names the group in its DAX, as in `CALCULATE([Total Sales], 'Time Intelligence'[Time Calculation] = "YTD")`
- an item of another calculation group that is itself used names it

A measure that nothing uses doesn't count, even if it names the group. Neither do items of the group that refer to each other.

A group with a `noSelectionExpression` is never listed. That expression changes measures when nothing filters the group, so the group matters even if no report shows it.

With several reports in the folder, one that uses the group is enough. The check doesn't run when there are no visuals to read. It skips a model when the only report beside it uses a published model, and, in a folder with several projects, models that no report there uses.

## Why it matters

A calculation item applies when someone picks it in a slicer or filter, when a visual is grouped by it, or when DAX asks for it. If none of that happens, the group changes no number.

The group is small and holds no data, so deleting it won't noticeably change model size or refresh time. It still has side effects:

- Reports treat every measure as the variant data type while the model has any calculation group. A dynamic format string that reuses a measure can then show an error.
- Power BI Desktop needs **Discourage implicit measures** on to create a calculation group. With it on, report authors can't add a number column to a visual as a value. They need a measure.
- Authors see a field in the **Data** pane and have to work out whether it can be trusted.

The finding can also point to a mistake: the slicer that should offer the items was removed, or never added.

## Example

**Before:** the model has this group, but no visual or filter in the report uses `Time Calculation`.

```tmdl
table 'Time Intelligence'

	calculationGroup
		precedence: 10

		calculationItem Current = SELECTEDMEASURE()

		calculationItem YTD = CALCULATE(SELECTEDMEASURE(), DATESYTD('Date'[Date]))

	column 'Time Calculation'
		dataType: string
		summarizeBy: none
		sourceColumn: Name
		sortByColumn: Ordinal

	column Ordinal
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: Ordinal

	partition 'Time Intelligence' = calculationGroup
```

**After:** the model is the same, and a matrix has the group's column in **Columns**. This is that part of its `visual.json`:

```json
"Columns": {
  "projections": [
    {
      "field": {
        "Column": {
          "Expression": { "SourceRef": { "Entity": "Time Intelligence" } },
          "Property": "Time Calculation"
        }
      },
      "queryRef": "Time Intelligence.Time Calculation"
    }
  ]
}
```

With `Total Sales` in **Values**, the matrix shows one column for Current and one for YTD. If nobody needs that, the other fix is to delete the table.

## How to fix it

First decide whether anyone needs the group. TrailsBI only sees the reports in the folder you gave it. Ask about other reports on the same model, and about Excel files connected to it.

### If the report should use it

1. In **Report view**, add the group's column (`Time Calculation` in the example) to a slicer, or to **Columns** of a matrix that has measures in **Values**.
2. For a slicer, open the **Format** pane and turn on **Single select** under **Slicer settings** > **Selection**. Without a `multipleOrEmptySelectionExpression` in the group, picking two items at once applies neither.
3. Check which visuals the slicer reaches. It changes every measure in them, including ones that already calculate a year to date or last year. Use **Format** > **Edit interactions** to leave visuals out.
4. Compare each item's result with a number you trust.
5. Save, and run TrailsBI again. The finding is gone.

### If nobody needs it, delete it

**Deleting a group breaks any report, bookmark, Excel file or DAX that names it.**

1. Open the group in TrailsBI's Lineage view, and look at what uses it and its column. Measures that nothing uses can still name it. Delete those too, or change their DAX.
2. Search the project's files for the group's name. This also finds bookmarks, and other calculation groups whose `noSelectionExpression` names it. If one does, keep the group: that expression runs without anyone picking an item.
3. In Power BI Desktop, open **Model view**. In the **Data** pane, select **Model** to see **Model explorer**.
4. Expand **Calculation groups**, right-click the group and delete it.
5. If it was the only calculation group, select the semantic model in **Model explorer** and look at **Discourage implicit measures**. Turn it off only if you want authors to add number columns as values again.
6. Run `trailsbi diff` against the earlier version. It should show the group gone and nothing broken. Then compare a few totals in the report, because `trailsbi diff` doesn't calculate numbers.

In a PBIP project you can do step 4 in the files. Save in Desktop first. Delete the group's `.tmdl` file and its `ref table` line in `model.tmdl`, and remove any entries for it in `definition/perspectives` and `definition/cultures`. Then select **Apply external changes** in Desktop (August 2026 release or later). It discards unsaved work in Desktop. In older versions, close the project before you edit and open it again after.

## When to leave it

- The model is shared, and reports or Excel files outside this folder use the group.
- Report authors or readers build their own visuals from this model, and the group is there for them.
- The `noSelectionExpression` of another calculation group names this one.
- You are still building the report.

## Good to know

- **A `noSelectionExpression` also protects what its group needs.** The group's columns and the measures its expressions use count as used. Another calculation group that the expression names in quotes may still be listed, so search for its name before you delete it.
- **A `multipleOrEmptySelectionExpression` doesn't count.** It applies only when someone picks several items, or a filter leaves none. A group that has it and that nothing uses is listed.
- **Used doesn't mean applied.** A slicer with nothing selected, or a filter with no value picked, passes the check.
- **Bookmarks aren't read.** If a bookmark holds the only filter on the group, the group is still listed. Deleting the group would break that bookmark's filter.
- **Any column counts.** A visual that shows only the group's `Ordinal` column passes too, though that column is only there for sorting.
- **The same group shows up in other rules.** Its columns are also listed under columns not used in the report, and measures that only its items use are listed under measures not used. Fix the group first and these go away with it, except measures you may then want to delete as well.

## Related rules

- [Calculation groups with no calculation items](calculation-groups-with-no-calculation-items.md)
- [Columns not used in the report](columns-not-used-in-reports.md)
- [Measures not used in the report](measures-not-used-in-reports.md)
- [Calculation items that ignore the measure](calc-items-ignore-the-measure.md)

## Links

- [Create calculation groups in Power BI](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
- [Calculation groups in Analysis Services tabular models](https://learn.microsoft.com/analysis-services/tabular-models/calculation-groups)
- [Slicer visual in Power BI](https://learn.microsoft.com/power-bi/visuals/power-bi-visualization-slicer-visual)
- [Use Model explorer in Power BI](https://learn.microsoft.com/power-bi/transform-model/model-explorer)
