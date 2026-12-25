# Avoid excessive bi-directional or many-to-many relationships

More than 30% of the model's relationships filter both ways or are many-to-many. That slows queries and makes totals hard to explain.

## What it checks

The model as a whole, so you get one finding at most. The rule counts the relationships that are at least one of these:

- **Cross filter direction** is **Both**, which includes every one-to-one relationship. `crossFilteringBehavior: automatic` in TMDL, which lets the engine choose the direction, counts as **Both**
- cardinality is many-to-many

A relationship that is both counts once. The rule divides the count by the number of relationships. Above 30% you get a finding. Exactly 30% passes. Inactive relationships count like the others. Relationships to the date tables that Power BI generates don't count at all.

The finding names the model, and its note gives the numbers, such as `3 of 6 relationships`. It doesn't say which ones. For that, look at [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md) in the Health view, which has a finding for each.

## Why it matters

**Numbers.** In a star schema, filters go one way: from dimensions to facts. Each relationship that filters both ways can open a second route between two tables. Power BI then picks a route by its own priority rules, refuses the change, or gives an error when a visual runs. The result can be a total that no one can explain from looking at the visual, and that shifts when somebody adds a relationship elsewhere.

**Speed.** Filtering both ways takes more processing, and Microsoft warns that the cost grows with the number of such relationships. Many-to-many relationships are joined at query time, because an import model stores no structure for them.

The 30% is a rule of thumb, not a limit in Power BI. One bad relationship in a model of 40 can do harm and never reach it, and a small model can pass it with nothing wrong. Read the finding as a reason to go through the list.

## Example

Before, `definition/relationships.tmdl` has two relationships that filter both ways and one many-to-many, `3 of 6 relationships`:

```tmdl
relationship sales_customer
	crossFilteringBehavior: bothDirections
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'

relationship sales_store
	crossFilteringBehavior: bothDirections
	fromColumn: Sales.'Store Key'
	toColumn: Store.'Store Key'

relationship sales_product
	fromColumn: Sales.'Product Key'
	toColumn: 'Product'.'Product Key'

relationship sales_date
	fromColumn: Sales.'Order Date'
	toColumn: 'Date'.Date

relationship budget_product
	toCardinality: many
	fromColumn: Budget.Category
	toColumn: 'Product'.Category

relationship budget_date
	fromColumn: Budget.Month
	toColumn: 'Date'.Date
```

After, the first two filter one way. The other four stay as they were:

```tmdl
relationship sales_customer
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'

relationship sales_store
	fromColumn: Sales.'Store Key'
	toColumn: Store.'Store Key'
```

That leaves 1 of 6. The many-to-many relationship is there for a reason: budgets are set per category, and a category has many products.

## How to fix it

**Changing a direction can change numbers with no error.** Measures that count rows or values of a dimension, such as customers per product, may start to show the same number on every row. Slicers list values that have no data. Row-level security can change too: if **Apply security filter in both directions** is on, find out which roles depend on it first, because without it people may see rows they shouldn't.

1. List the relationships from the rule linked above, or open **Model view**: a double arrowhead means both directions, and `*` at both ends means many-to-many.
2. For each one, find out why it was set that way. Use the table below. Start with those nobody can explain.
3. Note the numbers of a few visuals that use the two tables.
4. In **Model view**, right-click the line and select **Properties**. Set **Cross filter direction** to **Single** and select **Save**. For many-to-many there are two single options: pick the one where the dimension filters the fact table. Change one relationship at a time.
5. Compare the numbers, then go on to the next.

| Why it's there | What to do instead |
| --- | --- |
| A slicer should only list values with data | Keep the relationship single. Add a measure such as `[Total Sales]` to the slicer's own filters in the **Filters** pane, with **is not blank** |
| A few measures count one dimension by another | Turn on both directions in those measures only, with `CROSSFILTER` (below) |
| One-to-one between two tables about the same thing | Merge the queries in Power Query into one table. A one-to-one can't be set to **Single** |
| Many-to-many because a dimension's key has duplicates | Find out why they're there: removing rows that differ loses data. Clean them up at the source or in Power Query, then change the cardinality so the dimension is the one side. From then on, a duplicate key makes the refresh fail |
| Many-to-many between two fact tables | Add dimensions that both tables relate to, each with a unique key |
| Two dimensions that are many-to-many, such as customers and accounts | Use a bridge table with one-to-many relationships, and set only one of them to **Both**: the one between the bridge and the dimension that filters the fact table |

A measure with its own direction:

```dax
Countries Sold To =
CALCULATE(
    DISTINCTCOUNT(Customer[Country]),
    CROSSFILTER(Sales[Customer Key], Customer[Customer Key], BOTH)
)
```

By product, it counts the countries of the customers who bought that product. Where nothing filters `Sales`, such as in a grand total, it counts every country in `Customer`, also those without sales. To count the customers themselves you don't need `CROSSFILTER`: `DISTINCTCOUNT(Sales[Customer Key])` reads the key from the fact table.

In a PBIP project, you can delete the line `crossFilteringBehavior: bothDirections` in `definition/relationships.tmdl` instead. Save your work in Desktop before you edit the file, then select **Apply external changes** in the banner that Desktop shows. Versions before August 2026 need the project closed and opened again. If the relationship also has `securityFilteringBehavior: bothDirections`, delete that too, once you've checked the roles. Single is the default. In a many-to-many relationship, check the direction first: without the line, the table in `toColumn` filters the table in `fromColumn`. If the dimension is in `fromColumn`, swap the two columns. One-to-one relationships need the line, so leave it there.

`trailsbi diff` compares the two versions and lists each relationship that changed, with the visuals that may show different numbers. It doesn't calculate the numbers: step 5 does. If roles filter any of these tables, test them with **View as** on the **Modeling** ribbon.

## When to leave it

- **The model is small.** With three relationships, one is enough for a finding. If it's a bridge table that needs it, there's nothing to fix.
- **Each one has a reason you can name**, such as a bridge between dimensions, or budgets at category level that filter one way. Write the reason down where the next person will see it.

## Good to know

- Setting a many-to-many relationship to **Single** doesn't lower the count, because it's still many-to-many. It's still worth doing: it closes the second direction, and it clears [Many-to-many relationships should be single-direction](many-to-many-relationships-should-be-single-direction.md).
- Adding ordinary relationships lowers the share and can make the finding go away. That doesn't make the others safer.
- The rule only counts. It doesn't look for tables that filters can reach by two routes, or tell a harmless relationship from a harmful one.

## Related rules

- [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md)
- [Many-to-many relationships should be single-direction](many-to-many-relationships-should-be-single-direction.md)
- [Avoid bi-directional relationships against high-cardinality columns](avoid-bi-directional-relationships-against-high-cardinality-columns.md)
- [Bi-directional or many-to-many relationships](ai-ambiguous-relationships.md)

## Links

- [Bi-directional relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-bidirectional-filtering)
- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Bidirectional relationships and ambiguity in DAX (SQLBI)](https://www.sqlbi.com/articles/bidirectional-relationships-and-ambiguity-in-dax/)
