# Calculation groups with no calculation items

This calculation group has no items, so there is nothing to pick in a slicer or visual. Add the missing items or delete the group.

## What it checks

TrailsBI looks at every calculation group in the semantic model and reports those with zero calculation items and no selection expression. A selection expression is a formula the group applies when nothing, or no single valid item, is selected: `noSelectionExpression` or `multipleOrEmptySelectionExpression`. Each finding names the calculation group. There is no note.

One item is enough to pass, whatever its formula does. Hidden groups are checked too.

## Why it matters

A calculation group is a set of formulas, its calculation items, that change the measures they are applied to. People apply one by choosing it in a slicer, a filter or a visual. With no items, there is nothing to choose.

An empty group is usually unfinished work, or what is left after its items were moved or lost in a merge. The second case matters most: with the default model settings, a measure filtered to a missing item such as "YTD" returns its normal value, with no error. The title can still say year to date while the number doesn't.

Even an empty group has side effects on the model:

- Power BI Desktop requires **Discourage implicit measures** to be on before it creates a calculation group. With it on, report authors can't drag a number column into a visual as a value. They need a measure.
- Reports treat every measure as the variant data type while the model has any calculation group. This can cause errors in dynamic format strings that reuse a measure.

Tabular Editor's documentation also warns that an empty group may fail validation when you deploy it to the Power BI service. If none of this touches you, the finding is only about tidiness.

## Example

**Before:** the group has its columns, but no items.

```tmdl
table 'Time Intelligence'

	calculationGroup
		precedence: 10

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

**After:** two items are added under `calculationGroup`. The columns and the partition stay the same.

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

`SELECTEDMEASURE()` stands for whichever measure the item is applied to. The YTD item assumes the model has a `Date` table with a `Date` column.

## How to fix it

First find out whether the group ever had items. If the project is in Git, look at the history of the group's file in `definition/tables`, or run `trailsbi diff` against an older version. If items were lost by accident, restore them with the same names, because reports and measures refer to items by name. Visuals and measures that still ask for those items change their numbers when the items come back, so check them.

### If the group is needed, add its items

1. In Power BI Desktop, open **Model view**. In the **Data** pane, select **Model** to see **Model explorer**.
2. Expand **Calculation groups**, right-click the group and select **New calculation item**.
3. Name the item and write its formula. Use `SELECTEDMEASURE()` where the measure goes.
4. Repeat for the other items. To change their order, right-click an item and move it up or down.
5. Put the group's column and a measure in a matrix, and compare the numbers with a result you trust.

In a PBIP project, you can add `calculationItem` lines inside the `calculationGroup` block of the group's file in `definition/tables` instead, as in the example. Save your work in Desktop before you edit the file, then select **Apply external changes** there (August 2026 release or later): it discards unsaved work. In older versions, close the project first and open it again after.

### If the group isn't needed, delete it

Deleting the group breaks visuals, slicers and filters that use its column, and any DAX that names it. Check first.

1. Open the group in TrailsBI's Lineage view and see what uses it and its column. Check reports kept outside this folder too, because TrailsBI can't see them.
2. Remove the group's column from those visuals and filters, and its name from any DAX.
3. In **Model explorer**, right-click the group and delete it.
4. Run `trailsbi diff` against the earlier version. Apart from the reports and DAX you edited, only the group should be gone.

In a PBIP project you can do step 3 in the files instead. Save in Desktop first, delete the group's file in `definition/tables`, and remove its `ref table` line from `model.tmdl`. Also remove any entries for it in `definition/perspectives` and `definition/cultures`. Then load the change in Desktop the same way as above.

If this was the model's only calculation group, look at **Discourage implicit measures** in the properties of the semantic model in **Model explorer**. Turn it off only if you want people to be able to aggregate columns directly in visuals.

## When to leave it

You are still building the group and will add its items before the model is published. Otherwise there is little reason to keep it.

## Good to know

- **A group with only selection expressions passes.** Such a group can change numbers without any items, so TrailsBI doesn't report it. It doesn't check whether those expressions are right, or whether the group deploys.
- **An item with no formula counts as an item.** The group passes this rule, and the item is reported by the rule on missing expressions instead.

## Related rules

- [Calculation groups not used in the report](calc-groups-not-used-in-reports.md)
- [Calculation items that ignore the measure](calc-items-ignore-the-measure.md)
- [Expression-reliant objects must have an expression](expression-reliant-objects-must-have-an-expression.md)

## Links

- [Create calculation groups in Power BI](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
- [Calculation groups in Analysis Services tabular models](https://learn.microsoft.com/analysis-services/tabular-models/calculation-groups)
- [Use Model explorer in Power BI](https://learn.microsoft.com/power-bi/transform-model/model-explorer)
- [Calculation Groups Should Contain Items (Tabular Editor)](https://docs.tabulareditor.com/en/kb/bpa-calculation-groups-no-items.html)
