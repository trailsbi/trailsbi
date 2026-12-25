# Reduce usage of long-length columns with high cardinality

A text column holds more than 500,000 different long values. It takes memory, makes the file bigger and slows down refresh.

## What it checks

Columns whose `LongLengthRowCount` annotation is above 500,000, in tables that hold data in the model: at least one partition is in Import or Dual mode. The finding names the column and its table. The note gives the number, such as "1,874,210 long values".

The annotation comes from a script that people run in Tabular Editor along with Microsoft's Best Practice Analyzer rules. For each text column, it counts the **different** values longer than 100 characters. Despite the name, it isn't a count of rows: one long sentence repeated on a million rows counts once.

TrailsBI doesn't read your data, so it relies on that number. It doesn't check it.

## Why it matters

An Import model keeps a dictionary for each text column: every different value, stored once. The rows then hold small numbers that point into it. That works well for a status with five values. When nearly every value is different, the dictionary holds nearly all the text, and it can be most of the column's size.

You pay for that in three places:

- **Memory and model size.** A shared capacity takes models up to 1 GB, and one comments column can use a good part of it.
- **Refresh.** All that text is read from the source and compressed, normally on every full refresh.
- **Visuals that use the column.** Grouping, searching or counting it means working through hundreds of thousands of values.

Your totals aren't wrong, and a visual that doesn't use the column isn't slowed down by reading it. If the model is far from its size limit and refresh is quick, this can wait.

## Example

A support model loads the full comment of every ticket. The report only shows how many tickets have one.

Before:

```tmdl
table Tickets

	column TicketKey
		dataType: int64
		summarizeBy: none
		sourceColumn: TicketKey

	column Status
		dataType: string
		summarizeBy: none
		sourceColumn: Status

		annotation LongLengthRowCount = 0

	column Comment
		dataType: string
		summarizeBy: none
		sourceColumn: Comment

		annotation LongLengthRowCount = 1874210

	partition Tickets = m
		mode: import
		source =
			let
				Source = Sql.Database("sql.contoso.com", "Support"),
				Tickets = Source{[Schema = "dbo", Item = "Tickets"]}[Data],
				Kept = Table.SelectColumns(Tickets, {"TicketKey", "Status", "Comment"})
			in
				Kept
```

After:

```tmdl
table Tickets

	column TicketKey
		dataType: int64
		summarizeBy: none
		sourceColumn: TicketKey

	column Status
		dataType: string
		summarizeBy: none
		sourceColumn: Status

		annotation LongLengthRowCount = 0

	column 'Has Comment'
		dataType: boolean
		summarizeBy: none
		sourceColumn: Has Comment

	partition Tickets = m
		mode: import
		source =
			let
				Source = Sql.Database("sql.contoso.com", "Support"),
				Tickets = Source{[Schema = "dbo", Item = "Tickets"]}[Data],
				Flagged = Table.AddColumn(Tickets, "Has Comment", each [Comment] <> null and [Comment] <> "", type logical),
				Kept = Table.SelectColumns(Flagged, {"TicketKey", "Status", "Has Comment"})
			in
				Kept
```

1.8 million comments became a column with two values. The text stays in the source. A measure that counted `Comment` now has to count the rows where `Has Comment` is true.

## How to fix it

**Removing a column breaks every visual, measure and relationship that uses it.** Look at what uses it first, including reports outside this project that connect to the same model: TrailsBI can't see those.

1. Check that the number is still right. In **DAX query view**, run this with your own table and column:

   ```dax
   EVALUATE
   ROW(
       "Rows", COUNTROWS(Tickets),
       "Different values", DISTINCTCOUNT(Tickets[Comment]),
       "Longer than 100", COUNTROWS(FILTER(DISTINCT(Tickets[Comment]), LEN(Tickets[Comment]) > 100)),
       "Longest", MAXX(DISTINCT(Tickets[Comment]), LEN(Tickets[Comment]))
   )
   ```

   **Longer than 100** is the number the rule uses.

2. See what the column costs. In DAX Studio, connect to the model and select **Advanced** > **View Metrics**, which shows the size of each column. Do it just after opening the file: sizes read right after a refresh can be too high.
3. Open the column in TrailsBI's Lineage view to see which visuals, measures and relationships use it.
4. Choose the fix that matches, from the sections below, and apply the change in Power Query.
5. Refresh, open the pages that used the column, and compare the two versions of the project with `trailsbi diff`.
6. If the column is still in the model, run the script again. Until then the old number stays in the project, and so does the finding.

### Nothing uses it, or a flag is enough

In Power Query, add the flag or category you need as a new column. Then select **Home** > **Choose columns** and clear the long one.

In a PBIP project, you can edit the files instead. Save in Desktop first. In the table's `.tmdl` file, under `definition/tables`, take the column out of the query and delete its `column` block. Do both: a `column` block whose source column is gone makes the refresh fail. Then select **Apply external changes** in Desktop's banner, which discards anything you haven't saved there. In versions before August 2026, close the project before you edit and open it again after.

### Only part of it is needed

Keep that part, such as the domain of a URL, an error code or the first line of a message. In Power Query, select the column, then **Transform** > **Extract**. Keep the column's name and the visuals that use it still work. Filters, measures and security roles that compare it with a full text stop matching, without an error, so change those too.

A category that repeats helps far more than a shorter text. The first 100 characters of each comment clear the finding once you run the script again, but they are still nearly all different: you save the characters you cut and no more. Rows that now have the same text are also grouped together in visuals, and a distinct count goes down.

### People read the full text, one row at a time

Keep the text out of the imported table and fetch it when asked:

- **From the source.** If the source has a web page for each record, load its key and build the link in a measure with its **Data category** set to **Web URL**.
- **From a DirectQuery table.** Load the key and the long text as a second table in DirectQuery mode, relate it to the first, and use it on a drillthrough page that shows a few rows. The source must support DirectQuery. An imported table can't be switched to DirectQuery in a Desktop file, so add it as a new table. This makes a composite model, where values from one source can be sent to another in a query. Read Microsoft's page on it first.

## When to leave it

- The text is what the report is about, such as survey answers or log messages that people search, and the model has room for it.
- The metrics in step 2 show that the column is a small share of the model.

## Good to know

- **It needs statistics.** Without VertiPaq annotations in the project, TrailsBI can't run this rule and doesn't list it. If the project has other statistics but not `LongLengthRowCount`, the rule runs and finds nothing. That doesn't mean there are no long columns.
- **To add the number**, run the script linked below in Tabular Editor while it's connected to the open model, save the changes back, then save the project in Desktop.
- **DirectQuery and Direct Lake tables are left out**, whatever their number. A DirectQuery table doesn't store the text in the model. A Direct Lake table does load a column into memory when a query needs it, so a long one can still cost you there.
- **Shorter values don't count.** A column of 36-character GUIDs is never found here, even with millions of different values. It can still be one of the largest in the model.
- **Splitting** a column into two loaded columns works for codes with a fixed structure, where each part repeats. It does little for free text. Do it in Power Query or the source: a calculated column adds to the model and leaves the original in place.
- **Hiding the column** saves no memory.
- Power BI's practical limit for one text value is about 32,000 characters.

## Related rules

- [Remove unnecessary columns](unnecessary-columns.md)
- [Columns not used in the report](columns-not-used-in-reports.md)
- [Split date and time](split-date-and-time.md)
- [Relationship columns should be of integer data type](relationship-columns-should-be-of-integer-data-type.md)

## Links

- [Data reduction techniques for Import modeling](https://learn.microsoft.com/power-bi/guidance/import-modeling-data-reduction)
- [Use composite models in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-composite-models)
- [Optimizing high cardinality columns in VertiPaq (SQLBI)](https://www.sqlbi.com/articles/optimizing-high-cardinality-columns-in-vertipaq/)
- [The script that counts long values (GitHub)](https://github.com/m-kovalsky/Tabular/blob/master/BestPracticeRule_LongLengthColumns.cs)
