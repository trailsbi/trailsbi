# Calculation groups with the same precedence

Two calculation groups share a precedence, so nothing says which applies first. Power BI can refuse to load such a model.

## What it checks

Two or more calculation groups in one semantic model with the same `precedence`. A group without a `precedence` line counts as 0, because 0 is the default. So two groups that both leave it out are reported, and so is one that leaves it out next to one that says `precedence: 0`.

Each group that shares a number is a finding of its own. The note gives the number, such as "precedence 0". Hidden groups count too. Groups in different semantic models are never compared.

## Why it matters

**The model may not load.** The engine behind Power BI wants every calculation group to have its own precedence, 0 or higher. It rejects duplicates with an error like "Calculation Group precedence must be greater or equal zero and unique within Model". You usually get here through the files: a group copied from another project, two branches that each added a group, or a script that left the number out. Fix it before you publish or hand over the project.

**The number you pick changes results.** When a visual uses an item from two groups, the group with the higher precedence is applied first, and its item goes around the other one. Take year to date and a daily average, for March 2027, with sales of 31,000 in January, 28,000 in February and 31,000 in March:

| Higher precedence | What is calculated | Result |
| --- | --- | --- |
| Time Intelligence | sales of the year so far / days of the year so far: 90,000 / 90 | 1,000 |
| Averages | sales of the year so far / days in March: 90,000 / 31 | 2,903 |

The second number is wrong, and nothing in the report says so.

**Formats follow it too.** If items from several groups have a dynamic format string, only the one from the group with the highest precedence is used.

## Example

Before, in two files:

```tmdl
table 'Time Intelligence'

	calculationGroup

		calculationItem YTD = CALCULATE(SELECTEDMEASURE(), DATESYTD('Date'[Date]))

table Averages

	calculationGroup

		calculationItem 'Daily Average' = DIVIDE(SELECTEDMEASURE(), COUNTROWS('Date'))
```

After:

```tmdl
table 'Time Intelligence'

	calculationGroup
		precedence: 20

		calculationItem YTD = CALCULATE(SELECTEDMEASURE(), DATESYTD('Date'[Date]))

table Averages

	calculationGroup
		precedence: 10

		calculationItem 'Daily Average' = DIVIDE(SELECTEDMEASURE(), COUNTROWS('Date'))
```

Each group has its own number, and year to date goes around the average. The columns and partitions of the two tables are left out here.

## How to fix it

**Decide the order first.** If an earlier version of the model worked, look up its numbers in your version history and keep that order. Changing the order of existing groups changes the numbers in reports that combine them, without an error.

If there is no earlier order, write out both nestings, as in the table above, and see which one gives the number you want. Often the group that shifts dates needs the higher precedence, so that its dates apply to everything in the other item. Microsoft's own examples use 20 for time intelligence, 10 for averages and 5 for currency conversion.

### In the project files

Use this if the project doesn't open.

1. If the project is open in Desktop, save it there. Loading your edit discards unsaved work.
2. In `definition/tables`, open the file of each group the finding names.
3. Set `precedence` in the `calculationGroup` block, one tab deeper than `calculationGroup`. Add the line if it isn't there. Use whole numbers from 0 up, each only once in the model. Only the order counts, so gaps such as 10, 20, 30 are fine and leave room for a new group.
4. Save the files, then open the project. If it was already open, select **Apply external changes** (August 2026 release or later). In older versions, close Desktop before you edit.

In a `model.bim` file, the property is `"precedence"` inside `"calculationGroup"`.

### In Power BI Desktop

If the model is open, you can set the order there:

1. In **Model view**, open the **Model** tab of the **Data** pane and select **Calculation groups**.
2. In the **Properties** pane, under **Precedence**, arrange the groups. The one with the highest precedence comes first.
3. Save the project.

To set exact numbers, open **TMDL view**, right-click a group in the **Data** pane and script it to a new tab. Change `precedence` to a number that no other group has, then select **Apply**.

### Check the result

In **DAX query view**, apply an item from each group to one measure, and compare with a number you worked out by hand. Use your own names for the columns, items and measure:

```dax
EVALUATE
SUMMARIZECOLUMNS(
    'Date'[Year],
    'Date'[Month],
    "YTD Daily Average",
        CALCULATE(
            [Total Sales],
            'Time Intelligence'[Time Calculation] = "YTD",
            Averages[Average Calculation] = "Daily Average"
        )
)
```

Don't check January only: both orders give the same result there. Do this for each pair of items that people combine.

TrailsBI's Lineage view shows which visuals use each group. Look first at the ones that use both. `trailsbi diff` compares the two versions of the project, but doesn't calculate numbers.

## When to leave it

Don't. Even if no report combines the groups, or the order makes no difference to the result, the engine still wants different numbers. In that case any order will do.

## Good to know

- Different numbers clear the finding, but they don't show that the order is right. TrailsBI can't judge that.
- A negative precedence isn't valid either. The rule only compares the numbers, so it doesn't report one.
- Precedence belongs to the whole group. You can't give one calculation item its own.
- It isn't the same as `ordinal`, which sets the order in which the items of one group are listed in a report.
- When you add or paste a group in Tabular Editor and its number is taken, Tabular Editor gives it one more than the highest in the model. That avoids the duplicate, but puts the new group first in the order. Check that you want that.

## Related rules

- [Calculation items that ignore the measure](calc-items-ignore-the-measure.md)
- [Calculation groups not used in the report](calc-groups-not-used-in-reports.md)
- [Calculation groups with no calculation items](calculation-groups-with-no-calculation-items.md)

## Links

- [Calculation groups in Analysis Services tabular models](https://learn.microsoft.com/analysis-services/tabular-models/calculation-groups)
- [Create calculation groups in Power BI](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
- [Calculation group properties (Tabular Editor)](https://docs.tabulareditor.com/en/references/object-properties/calculation-groups.html)
- [Understanding Calculation Group Precedence (SQLBI)](https://www.sqlbi.com/articles/understanding-calculation-group-precedence/)
