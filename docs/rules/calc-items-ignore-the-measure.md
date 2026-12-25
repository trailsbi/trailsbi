# Calculation items that ignore the measure

A calculation item that never refers to the selected measure replaces every measure it's applied to with the same result, often under the wrong format.

## What it checks

Every calculation item in the model. An item is listed when neither its expression nor the DAX functions (user-defined functions) it calls use any of these:

- `SELECTEDMEASURE()`
- `ISSELECTEDMEASURE()`
- `SELECTEDMEASURENAME()`
- `SELECTEDMEASUREFORMATSTRING()`

The finding names the item and its calculation group. It has no note. Comments and text in quotes don't count, so `[Total Sales] // was SELECTEDMEASURE()` is listed. The item's dynamic format string isn't read.

## Why it matters

When a calculation item is applied, its expression takes the place of the measure. `SELECTEDMEASURE()` is how the original measure gets back in. Without it, the measure in the visual makes no difference.

Take a "Last Year" item written as `CALCULATE([Total Sales], ...)`. It's right for Total Sales. Put Total Cost in the same matrix and its Last Year column shows last year's sales, with no error. Unless the item has its own dynamic format string, the format still comes from the original measure, so a margin percentage can show a sales amount as a percentage.

This is a question of correct numbers, and it's serious if the group is used with more than one measure. If the item was written to replace the measure, nothing is wrong.

## Example

Before:

```tmdl
table 'Time Intelligence'

	calculationGroup
		precedence: 10

		calculationItem Current = SELECTEDMEASURE()

		calculationItem 'Last Year' = CALCULATE([Total Sales], SAMEPERIODLASTYEAR('Date'[Date]))
```

After:

```tmdl
table 'Time Intelligence'

	calculationGroup
		precedence: 10

		calculationItem Current = SELECTEDMEASURE()

		calculationItem 'Last Year' = CALCULATE(SELECTEDMEASURE(), SAMEPERIODLASTYEAR('Date'[Date]))
```

`SELECTEDMEASURE()` stands where `[Total Sales]` was. Total Sales gives the same result as before, and every other measure now shows its own last year. The group's columns are left out here.

## How to fix it

**This changes numbers in reports that apply the item to other measures.** That's the point of the fix, but tell the people who read them.

1. In TrailsBI's Lineage view, open the calculation group. **Measures it can change** lists the measures it meets in the reports that were read. It doesn't list measures that pick the item in their own DAX, such as `CALCULATE([Total Cost], 'Time Intelligence'[Time Calculation] = "Last Year")`. For those, open the group's column and see which measures use it.
2. Decide what the item should do with each of them, and pick one of the cases below.
3. In Power BI Desktop, open **Model view**. In the **Data** pane, on the **Model** tab, select the item under its calculation group, and change the expression in the formula bar.
4. In a matrix, put the calculation group's column on **Columns** and two or more measures in **Values**. Check that each measure shows its own result, in the right format.

In a PBIP project you can edit the `calculationItem` in the group's `.tmdl` file, under `definition/tables`. If the project is open in Desktop, save it there first, edit the file, then select **Apply external changes** in Desktop (August 2026 release or later). This discards anything you haven't saved in Desktop. In an older version, close the project before you edit and open it again after.

`trailsbi diff` compares the two versions of the project and shows the changed expression. It doesn't calculate the numbers: step 4 does that.

### The item should work for any measure

Replace the measure's name with `SELECTEDMEASURE()`, as in the example. This is the usual case for time intelligence and currency conversion.

### The item only makes sense for some measures

Name them with `ISSELECTEDMEASURE`, and return `SELECTEDMEASURE()` for the rest:

```dax
IF(
    ISSELECTEDMEASURE([Total Sales]),
    DIVIDE([Total Sales], [Sales Target]),
    SELECTEDMEASURE()
)
```

Other measures then show their normal value under this item. To leave them empty, take out the last argument: `IF` then returns blank.

If the item has a dynamic format string, such as a percentage, give that the same condition, with `SELECTEDMEASUREFORMATSTRING()` for the rest.

### The item is really a measure

A fixed target or a single KPI doesn't need a calculation item. Create a measure with the same expression and put it in the visuals. Before you delete the item, look for slicers, filters and measures that select it by name. They don't follow you to the new measure.

## When to leave it

- **The item replaces the measure on purpose.** Some groups work as a switch: one placeholder measure in the visual, and items that return `[Total Sales]`, `[Total Cost]` or `[Margin]`. Leave them if the group is only used with that placeholder. A field parameter (**Modeling** > **New parameter** > **Fields**) is another way to let readers choose a measure, and each measure keeps its own format.
- **The item is a separator.** An item that returns `BLANK()` or an empty text, only to leave a gap in a matrix, is meant to ignore the measure.

## Good to know

- An item with `ISSELECTEDMEASURE` can still ignore the measure. `IF(ISSELECTEDMEASURE([Total Sales]), [Sales Target], 0)` gives 0 for everything else, and the rule doesn't report it.
- An item that passes the measure to a DAX function, as in `PriorYear(SELECTEDMEASURE())`, isn't reported, even if the function never uses what it's given.
- An item with no expression is listed too.
- `ISSELECTEDMEASURE([Total Sales])` looks at the measure in the visual, not at the measures inside it. A margin measure that uses Total Sales isn't changed by such an item.
- Selection expressions, which apply when no item or several items are selected, aren't checked.
- Prefer `ISSELECTEDMEASURE` to comparing `SELECTEDMEASURENAME()` with a text. If you rename a measure in Desktop, the first is updated and the text isn't.

## Related rules

- [Calculation groups with the same precedence](calc-groups-same-precedence.md)
- [Calculation groups not used in the report](calc-groups-not-used-in-reports.md)

## Links

- [Create calculation groups in Power BI](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
- [SELECTEDMEASURE function (DAX)](https://learn.microsoft.com/dax/selectedmeasure-function-dax)
- [ISSELECTEDMEASURE function (DAX)](https://learn.microsoft.com/dax/isselectedmeasure-function-dax)
- [Using calculation groups to selectively replace measures in DAX expressions (SQLBI)](https://www.sqlbi.com/articles/using-calculation-groups-to-selectively-replace-measures-in-dax-expressions/)
