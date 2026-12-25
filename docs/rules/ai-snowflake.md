# Tables on both sides of relationships (snowflake)

One business thing, such as a customer, is spread over a chain of tables. Copilot has more tables to search and longer paths to follow.

## What it checks

Tables that sit in the middle of a chain of active relationships: at least one starts from the table, and at least one other leads to it. In TMDL, the table is in one relationship's `fromColumn` and in another's `toColumn`. The "from" side is normally the many side.

In `Sales → Customer → City → Country` you get two findings, `Customer` and `City`. `Country`, at the end of the chain, isn't listed, though it's part of the same problem.

Each finding names the table and has no note. Tables hidden in the model or in the AI data schema count too. Inactive relationships don't, and neither do the date tables that Power BI makes for auto date/time.

## Why it matters

Someone asks "What were net sales by country in March 2027?" To answer, Copilot has to find the country in a table that isn't directly related to `Sales`. In a snowflake, three things make that harder:

- **Look-alike columns.** Outer tables often have a column called just `Name`. `Customer[Name]`, `City[Name]` and `Country[Name]` are easy to mix up.
- **More to search.** Each extra table brings its own keys, and often only one or two useful columns.
- **No shared hierarchy.** A hierarchy can't use columns from more than one table, so the model can't offer Country > City as one drill path.

Microsoft recommends a star schema for models that Fabric data agents query, and for Copilot it suggests dimension tables that hold their own descriptive columns, such as a customer table with the city in it.

This is a risk, not an error. The relationships still work, and Copilot can answer correctly across a chain. A short chain with clear names may never cause a wrong answer. If nobody asks AI questions about this model, only the ordinary costs of a snowflake are left: more tables for people to look through, and sometimes slower visuals.

## Example

Before, in `relationships.tmdl`:

```tmdl
relationship Sales_Customer
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'

relationship Customer_City
	fromColumn: Customer.'City Key'
	toColumn: City.'City Key'

relationship City_Country
	fromColumn: City.'Country Key'
	toColumn: Country.'Country Key'
```

After, only the first relationship is left:

```tmdl
relationship Sales_Customer
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'
```

`Customer` now holds the city and the country, and a hierarchy that says how they fit together:

```tmdl
table Customer

	column 'Customer Key'
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: Customer Key

	column 'Customer Name'
		dataType: string
		summarizeBy: none
		sourceColumn: Name

	column City
		dataType: string
		summarizeBy: none
		sourceColumn: City

	column Country
		dataType: string
		summarizeBy: none
		sourceColumn: Country

	hierarchy Geography

		level Country
			column: Country

		level City
			column: City
```

The `Customer` query brings in the two names:

```powerquery
let
    Source = Sql.Database("sql.contoso.com", "Shop", [CreateNavigationProperties = false]),
    Customers = Source{[Schema = "dbo", Item = "Customer"]}[Data],
    JoinCity = Table.NestedJoin(Customers, {"City Key"}, City, {"City Key"}, "CityRow", JoinKind.LeftOuter),
    AddCity = Table.ExpandTableColumn(JoinCity, "CityRow", {"Name", "Country Key"}, {"City", "Country Key"}),
    JoinCountry = Table.NestedJoin(AddCity, {"Country Key"}, Country, {"Country Key"}, "CountryRow", JoinKind.LeftOuter),
    AddCountry = Table.ExpandTableColumn(JoinCountry, "CountryRow", {"Name"}, {"Country"}),
    Result = Table.RemoveColumns(AddCountry, {"City Key", "Country Key"})
in
    Result
```

`City` and `Country` are still queries, but no longer tables in the model. The expand steps rename their `Name` columns to `City` and `Country`, and the customer's own `Name` is `Customer Name` in the model.

## How to fix it

**Removing the outer tables breaks every visual, measure, hierarchy, verified answer and security role that uses them**, also in other reports that connect to the published model. Add the new columns first, move everything over, and remove the old tables last.

If the listed table is a fact table, such as an order header between order lines and customers, don't follow these steps. See [Consider a star-schema instead of a snowflake architecture](snowflake-schema-architecture.md#if-the-table-is-an-order-header).

1. In TrailsBI's Lineage view, note what uses each outer table's columns and measures. It shows only the reports in the folder you open. Keep a copy of the project to compare with.
2. In Power BI Desktop, select **Transform data**, select the inner table's query (`Customer`), then **Home** > **Merge queries**. If you can change the source, join the tables in a view there instead. Direct Lake tables have no Power Query step, so for those, make the joined table in the lakehouse or warehouse.
3. Choose the next table out, select the key column in both, and keep **Left outer**, so that no customer is dropped. The two key columns must have the same data type.
4. Expand the new column. Take only the columns people ask about, any columns that sort them, and the key to the next table. Give each a name that is clear without its table: `Country`, not `Name`. Repeat for the next table out.
5. Select **Close & Apply**. Leave the old tables in place for now.
6. Set up the new columns: descriptions, **Sort by column**, data category. Create the hierarchy.
7. Point visuals, filters and measures at the new columns. Move measures stored in the outer tables to another table, or they go when the table goes. In **Manage roles**, rewrite filters on an outer table as filters on `Customer`, and test them with **View as**. Do this before you remove a table: a filter on a table that's gone protects nothing.
8. Open **Prep data for AI**. Select the new columns in **Simplify data schema**. Set up again any verified answer that used the old columns, and correct AI instructions that name the old tables.
9. In Power Query, right-click each outer query and clear **Enable load**. This takes the table and its relationships out of the model, while the merge can still use the query. Then remove the outer keys from `Customer`, if nothing else uses them.
10. Compare totals by city and by country with the old version. `trailsbi diff` shows what was removed and what that affects, but it doesn't calculate numbers. Then close and reopen the **Copilot** pane and ask the questions that cross the old chain.

In a PBIP project, these changes are spread over `definition/tables/Customer.tmdl`, `definition/relationships.tmdl` and the outer tables' files. Desktop is safer here, because it edits them together.

### If you keep the chain

You can still make it easier for Copilot. The finding stays, but the risk is smaller:

- Rename the outer tables' columns so that each name is clear without its table, such as `Country Name`. Renaming can break other reports that connect to the model.
- Leave keys out of the AI data schema. Relationships keep working across fields you leave out.
- Describe the outer table in the first 200 characters of its description: "Country of the customer's city. Use for sales by country."
- Add a verified answer for the questions people ask most.

## When to leave it

- **The outer table filters another fact table.** If sales targets are set per country, `Country` needs its own table for an ordinary one-to-many relationship.
- **A dimension has its own date.** `Customer` with a sign-up date related to a date table is listed. That can be deliberate.
- **The dimension is very large.** Repeating many wide columns in it can make the model bigger. Measure both ways.
- **Copilot already answers well.** If you've tested the questions people ask and checked the numbers, the change can wait.

## Good to know

- The rule looks at the shape of the relationships, not at what the tables hold. It can't tell a snowflaked dimension from an order header or a deliberate chain.
- Hiding the table, or leaving it out of the AI data schema, doesn't clear the finding.
- Making a relationship in the chain inactive can clear the finding, but it isn't a fix. Filters stop passing through it, so sales by country would show the same total for every country.
- AI instructions can explain a chain, but they aren't enforced, and they can't correct a wrong relationship.
- After the merge, a country with no customers is gone from the model. A measure that counted rows of `City` needs another way to count: a distinct count of city names treats two cities with the same name as one.
- Each outer key must be unique, or the merge duplicates customers and the relationship to `Sales` fails at refresh. Text keys that differ only in upper and lower case match in a relationship, but not in a merge that Power Query runs itself. Look for new blanks in the added columns.
- The performance rule for snowflakes uses the same condition, so one fix clears both.

## Related rules

- [Consider a star-schema instead of a snowflake architecture](snowflake-schema-architecture.md)
- [Bi-directional or many-to-many relationships](ai-ambiguous-relationships.md)
- [No AI data schema](ai-no-schema.md)

## Links

- [Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Configure semantic model sources in Fabric data agent](https://learn.microsoft.com/fabric/data-science/data-agent-semantic-model-sources)
- [Merge queries overview](https://learn.microsoft.com/power-query/merge-queries-overview)
