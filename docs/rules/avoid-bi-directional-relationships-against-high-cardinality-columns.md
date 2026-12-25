# Avoid bi-directional relationships against high-cardinality columns

A relationship on a column with over 100,000 distinct values filters both ways. That makes queries slower and can send filters to tables you didn't expect.

## What it checks

Columns that meet both of these conditions:

- The column has more than 100,000 distinct values, according to statistics stored in the model.
- It is on either side of an active relationship whose cross filter direction is **Both**. `crossFilteringBehavior: automatic` in TMDL, which lets the engine choose the direction, counts as **Both**.

One-to-one relationships are left out, because they can't be anything but both ways. Inactive relationships are left out too.

The finding names the column and its table. The note gives the count, such as "530,118 distinct values". Each column counts separately, so one relationship can give two findings: one for the key in the fact table and one for the key in the dimension.

The count isn't in a project by default. If the model has no VertiPaq statistics, the rule doesn't run. "Good to know" below says how to add them.

## Why it matters

**Speed.** In a one-to-many relationship, a filter normally goes from the one side to the many side: pick a customer, get their sales. With **Both**, it also goes back: pick a product, and the engine has to find which customers are left. That return trip costs more than the normal one, and the cost grows with the number of key values. In an extreme SQLBI test, with 1.4 billion rows and 94 million order numbers, a distinct count across a bi-directional relationship used about seven times the storage engine CPU of the same count in a star schema, plus 17 minutes in the formula engine, which runs on one thread. Your model is probably far smaller, so measure before you expect a big gain.

**Numbers.** The return trip can continue. If `Customer` also filters `Returns`, a filter on `Product` can go through `Sales` to `Customer` and on to `Returns`, and change totals there. With more than one such path, it becomes hard to say which one a number came from.

100,000 is a point to start looking, not a point where queries become slow.

## Example

Before, the relationship filters both ways so that one measure can count cities by product:

```tmdl
relationship sales_customer
	crossFilteringBehavior: bothDirections
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'

table Sales

	measure 'Cities Sold To' = DISTINCTCOUNT(Customer[City])
```

After:

```tmdl
relationship sales_customer
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'

table Sales

	measure 'Cities Sold To' =
			CALCULATE(
			    DISTINCTCOUNT(Customer[City]),
			    CROSSFILTER(Sales[Customer Key], Customer[Customer Key], BOTH)
			)
```

The relationship now filters from `Customer` to `Sales` only, which is the default. The measure asks for the other direction itself, so only queries that use it pay for it.

## How to fix it

**This can change numbers without an error.** After the change, a measure that counts or lists rows of the dimension no longer responds to filters that reached it through the fact table. `Cities Sold To` without `CROSSFILTER` would show the same number for every product. Slicers can also start to list items with no data.

**Check row-level security first.** If **Apply security filter in both directions** is selected on the relationship (`securityFilteringBehavior: bothDirections` in TMDL), a role may depend on it to restrict the dimension. Without it, people could see rows they shouldn't. Work out how the role filters each table before you change anything.

**`CROSSFILTER` can fail under row-level security.** It can't change the filter direction from a table that has row-level security applied. A measure that works for you can then return an error for people in a role. If a role filters either table, test the new measure in that role before you publish. `TREATAS` is a possible way around it.

1. Find what needs the return direction. In TrailsBI's Lineage view, look up the dimension's columns and see which measures, slicers and visuals use them. Note today's results for those, split by a field from another dimension. Lineage sees only the reports in the folder you give it, so check other reports that use this semantic model too.
2. Fix the measures:
   - To count the keys that have sales, count them in the fact table: `DISTINCTCOUNT(Sales[Customer Key])`. No return trip is needed. The total can differ from before: a count in the dimension also includes customers with no sales when nothing filters `Sales`.
   - To work with other columns of the dimension, add `CROSSFILTER` as in the example.
3. Fix the slicers that should list only items with data. Select the slicer, add a measure such as `Total Sales` to **Filters on this visual**, and set it to **is not blank**.
4. In **Model view**, double-click the relationship line. Set **Cross filter direction** to **Single** and save.
5. Compare the results with the ones from step 1, and test each role with **View as** on the **Modeling** ribbon.

In a PBIP project, you can instead delete the line `crossFilteringBehavior: bothDirections` from the relationship in `definition/relationships.tmdl`, and `securityFilteringBehavior: bothDirections` with it if it's there. Save your work in Desktop before you edit the file, then select **Apply external changes** in the banner that Desktop shows. Versions before August 2026 need the project closed and opened again.

`trailsbi diff` compares the two versions of the project and shows what changed in the model. It doesn't calculate numbers, so step 5 is still needed.

## When to leave it

- **A bridge table between two dimensions**, such as customers and accounts. One of its relationships has to filter both ways for the filter to cross the bridge, unless each measure asks for it with `CROSSFILTER`.
- **Security that relies on it**, when you have no other way to restrict the table.
- **You measured it.** Record the page in **Performance analyzer** with each setting. If there's no real difference and no filter goes where it shouldn't, it can stay.

## Good to know

- **Where the count comes from.** The rule reads an annotation called `Vertipaq_Cardinality` on each column. Power BI Desktop doesn't write it. A Tabular Editor script does, from a VertiPaq Analyzer (`.vpax`) file or a live connection. The Best Practice Rules page under Links has both scripts.
- **The count can be old.** It's a copy from the day the script ran. Run it again after the data has changed a lot. Columns without the annotation are skipped, even if they have millions of values.
- **An inactive relationship can still cost time.** It gives no finding, but if it's set to **Both** and a measure turns it on with `USERELATIONSHIP`, it filters both ways in that measure.
- **`CROSSFILTER` moves the cost, it doesn't remove it.** The measure that uses it can still be slow.
- **Fewer key values help in either direction.** If the dimension holds customers who never appear in any fact table, and no report needs them, filter them out in Power Query.

## Related rules

- [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md)
- [Avoid excessive bi-directional or many-to-many relationships](avoid-excessive-bi-directional-or-many-to-many-relationships.md)
- [Many-to-many relationships should be single-direction](many-to-many-relationships-should-be-single-direction.md)

## Links

- [Bi-directional relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-bidirectional-filtering)
- [CROSSFILTER (DAX Guide)](https://dax.guide/crossfilter/)
- [Header/Detail vs Star Schema models in Tabular and Power BI (SQLBI)](https://www.sqlbi.com/articles/header-detail-vs-star-schema-models-in-tabular-and-power-bi/)
- [Best Practice Rules: loading VertiPaq statistics (Microsoft on GitHub)](https://github.com/microsoft/Analysis-Services/tree/master/BestPracticeRules)
