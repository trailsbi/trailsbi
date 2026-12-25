# Bi-directional or many-to-many relationships

Relationships that filter both ways or are many-to-many can give Copilot a total that looks right and isn't. AI instructions can't correct that.

## What it checks

Every active relationship that has at least one of these settings:

- **Cross filter direction** is **Both**. `crossFilteringBehavior: automatic` in TMDL, which lets the engine choose, counts as **Both**.
- **Cardinality** is **Many to many**, whatever its direction.

Each finding names the two columns, such as `Sales[Customer Key] → Customer[Customer Key]`. The note says `both directions`, `many-to-many`, or `many-to-many, both directions`. Three kinds aren't listed: inactive relationships, one-to-one relationships (they always filter both ways, and match each row once), and those to the date tables that Power BI generates.

The rule doesn't look for an actual ambiguous path. It lists the settings that can cause one, for you to check.

## Why it matters

In a report, someone chose which fields go together and probably checked the result. Copilot and data agents write a new query for each question, and people ask for combinations nobody tested. The query runs over your relationships as they are.

- **Both directions**: a filter can travel through a fact table to tables it has no real connection with. There can also be more than one route between two tables. Power BI then chooses by its own priority rules, or gives an error when it can't.
- **Many-to-many**: rows without a match disappear from a grouped result, with no (Blank) row to show it. A value stored at a higher level, such as a budget per category, repeats for every product when someone asks for it by product.

The answer comes back as a normal number, with no warning. Microsoft says to correct relationships in the model, because instructions can't make up for wrong ones.

Reports on the same model have the same risk. If nobody asks AI questions about it, use the Health view's rules on relationships instead: they cover speed and security as well.

## Example

`Sales` and `Returns` both relate to `Customer`. Only `Sales` relates to `Store`. Someone set the relationship between `Sales` and `Customer` to **Both** for a slicer.

Before:

```tmdl
relationship sales_customer
	crossFilteringBehavior: bothDirections
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'

relationship sales_store
	fromColumn: Sales.'Store Key'
	toColumn: Store.'Store Key'

relationship returns_customer
	fromColumn: Returns.'Customer Key'
	toColumn: Customer.'Customer Key'
```

After:

```tmdl
relationship sales_customer
	fromColumn: Sales.'Customer Key'
	toColumn: Customer.'Customer Key'

relationship sales_store
	fromColumn: Sales.'Store Key'
	toColumn: Store.'Store Key'

relationship returns_customer
	fromColumn: Returns.'Customer Key'
	toColumn: Customer.'Customer Key'

relationship returns_store
	fromColumn: Returns.'Store Key'
	toColumn: Store.'Store Key'
```

The first relationship now filters one way, and `Returns` has its own relationship to `Store`.

Take two customers. Ana bought in both stores and returned 3 items: 1 in North, 2 in South. Ben bought only in South and returned 2 items there. Someone asks Copilot for returned items by store:

| Store | Before | After |
| --- | --- | --- |
| North | 3 | 1 |
| South | 5 | 4 |
| Total | 5 | 5 |

Before, the filter goes from `Store` to `Sales`, to `Customer`, to `Returns`. The result is everything returned by customers who ever bought in that store. It looks like an answer to the question, and it isn't.

If you only change the direction and don't add `returns_store`, both stores show 5. That's still wrong, but easier to notice.

## How to fix it

**Changing a relationship can change numbers in every report on the model, without an error.** Save a copy or commit the project first, and change one relationship at a time.

1. In **Model view**, find the relationship in the finding. A double arrowhead means both directions, and `*` at both ends means many-to-many.
2. Find out why it's set that way, and replace what depends on it:

   | Why it's there | What to do instead |
   | --- | --- |
   | A slicer should list only values with data | Add a measure to the slicer's **Filters on this visual**, set to **is not blank** |
   | A measure counts one dimension by another | Use `CROSSFILTER` in that measure only (below) |
   | A dimension's key has duplicates | Clean them up in the source or in Power Query, then set the cardinality to one-to-many. A duplicate that comes back makes the refresh fail |
   | Two fact tables are related directly | Relate both to shared dimensions |

3. If the model has row-level security, look at **Apply security filter in both directions** on the relationship. A role may depend on it. Don't go on until those rows are secured another way, or people may see data they shouldn't.
4. Double-click the relationship's line and set **Cross filter direction** to **Single**. For many-to-many there are two single options: choose the one where the dimension filters the fact table.
5. Compare the numbers in your reports with the earlier version. `trailsbi diff` lists the relationships that changed and the visuals that may show different numbers. It doesn't calculate them. Test roles with **View as** on the **Modeling** tab.
6. Ask Copilot questions that cross the tables you changed, such as returns by store, and compare each answer with a number you've checked.

The measure from step 2 turns on both directions for one calculation:

```dax
Customer Countries =
CALCULATE(
    DISTINCTCOUNT(Customer[Country]),
    CROSSFILTER(Sales[Customer Key], Customer[Customer Key], BOTH)
)
```

Give such a measure a clear name, so that Copilot can match it to the question. If a role filters one of the two tables, test the measure with **View as**: it can [fail for people in that role](avoid-the-userelationship-function-and-rls-against-the-same-table.md).

### In the files

In a PBIP project, edit `definition/relationships.tmdl`. Save your work in Desktop first, because loading the change discards unsaved work. After the edit, select **Apply external changes** in Desktop. Versions before August 2026 need the project closed and opened again.

- For a single direction, delete the `crossFilteringBehavior` line, and `securityFilteringBehavior: bothDirections` if it's there and step 3 is done. The table in `toColumn` then filters the table in `fromColumn`. In a many-to-many relationship, swap the two columns if the dimension is in `fromColumn`.
- For many-to-one, delete `toCardinality: many`. The table with unique keys has to be the one in `toColumn`.

## When to leave it

- **A bridge table between two dimensions**, such as customers and joint accounts. One of its relationships has to filter both ways. One is enough. Balances by customer then don't add up to the total, because a joint account counts for each holder. That's correct, but say so in the AI instructions.
- **A fact table with less detail than the dimension**, such as a budget by product category. Keep it many-to-many, with a single direction from the dimension. Make the measure return blank below the level the budget is stored at, so an AI question by product doesn't get the category's budget on every row.

Before you keep one, test the questions people are likely to ask across it.

## Good to know

- **Single direction doesn't clear a many-to-many relationship.** It still gets the finding, also when it's modelled correctly. The rule can't tell from the files.
- **An inactive relationship isn't listed, but a measure can still turn it on** with `USERELATIONSHIP`. If it filters both ways or is many-to-many, check the measures that do. Making a relationship inactive clears the finding, but its filters stop too, so don't do it only for that.
- **Hiding tables from AI doesn't help.** Relationships keep working through tables left out of the AI data schema, and the finding stays.
- **The Health view lists these relationships too**, under [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md), together with inactive and one-to-one ones. That page has more on finding and cleaning duplicate keys. Here the finding is a warning and counts towards the AI readiness score.

## Related rules

- [Check if bi-directional and many-to-many relationships are valid](check-if-bi-directional-and-many-to-many-relationships-are-valid.md)
- [Many-to-many relationships should be single-direction](many-to-many-relationships-should-be-single-direction.md)
- [Tables on both sides of relationships (snowflake)](ai-snowflake.md)
- [No AI instructions](ai-no-instructions.md)

## Links

- [Optimize your semantic model for Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-evaluate-data)
- [Model relationships in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-relationships-understand)
- [Bi-directional relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-bidirectional-filtering)
- [Many-to-many relationship guidance](https://learn.microsoft.com/power-bi/guidance/relationships-many-to-many)
