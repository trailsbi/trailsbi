# Partition name should match table name for single partition tables

A table's only partition has a different name than the table. Reports don't notice, but refresh scripts and logs are harder to read.

## What it checks

Every table that has exactly one partition and no incremental refresh policy. If the partition's name isn't the same as the table's name, the table gets a finding. The finding names the table, and the note gives the partition's current name, for example `partition Category-34abe436-ef01-4934-b972-58045158c388`.

The names have to be equal character for character, including upper and lower case. The kind of partition doesn't matter: Power Query tables, calculated tables and calculation groups all count.

Three kinds of tables are skipped:

- Tables with two or more partitions, because their partitions need names of their own.
- Tables with an incremental refresh policy (`refreshPolicy` in TMDL). The Power BI service creates and names their partitions by period, such as a year or a month.
- The hidden date tables that Auto date/time creates.

## Why it matters

A partition holds a table's data and the query that loads it. Most tables have one, and Power BI Desktop shows it only in TMDL view, so its name is easy to miss.

This is tidiness. The name has no effect on numbers, visuals, DAX, model size or refresh speed.

It matters where people or scripts work with partitions by name:

- **Refresh scripts.** The enhanced refresh API and TMSL can refresh one partition, named together with its table. If the two names are the same, nobody has to look up an ID first.
- **Refresh details.** For an enhanced refresh, the API lists the table and partition names with their status. A partition named after an old table name or with a long ID makes that list harder to read.
- **Files.** In a Power BI project, the partition name is in the table's TMDL file, where a leftover name can mislead a reviewer.

If you do none of this, you can fix it whenever you're editing the table anyway.

## Example

The `Category` table has one partition, whose name ends in an ID.

**Before:**

```tmdl
table Category

	column Category
		dataType: string
		sourceColumn: Category

	partition Category-34abe436-ef01-4934-b972-58045158c388 = m
		mode: import
		source =
				let
					Source = Sql.Database("sql.contoso.com", "Sales"),
					Category = Source{[Schema="dbo",Item="Category"]}[Data]
				in
					Category
```

**After:**

```tmdl
table Category

	column Category
		dataType: string
		sourceColumn: Category

	partition Category = m
		mode: import
		source =
				let
					Source = Sql.Database("sql.contoso.com", "Sales"),
					Category = Source{[Schema="dbo",Item="Category"]}[Data]
				in
					Category
```

Only the name after `partition` is different. The type (`m`), the mode and the query stay the same.

## How to fix it

Visuals and measures don't refer to partitions, so the new name can't break them. A script, pipeline or notebook that names the old partition can fail. Search those for the name in the note first, and change them when you publish.

A renamed partition can also end up empty until the next refresh, because the model may treat it as a new one. Plan a refresh of the table if you deploy the change without its data, for example through Git integration or the XMLA endpoint.

Change the partition's name, not the table's. Renaming the table can break reports.

In Power BI Desktop:

1. Save a copy of the file, or commit the project.
2. Open **TMDL view** on the left side of the window.
3. In the **Data** pane, right-click the table and select **Script TMDL**, then a new tab. You get a `createOrReplace` script of the whole table.
4. Find the line that starts with `partition`. Replace the name between `partition` and `=` with the table's name. If the name has spaces or other special characters, put it in single quotes, as on the `table` line: `partition 'Order Lines' = m`.
5. Leave the rest of the script as it is. It replaces the table and everything in it, so a column or measure you delete from the script is deleted from the model.
6. Select **Preview**. The partition's name should be the only real difference. Some properties may be listed in another order.
7. Select **Apply**.
8. Check that the table still has its rows. TMDL view doesn't refresh data, so if the table is empty, refresh it. Then save.

In a Power BI project, it's quicker to edit the file:

1. Save the project in Power BI Desktop.
2. Open the table's file in `definition/tables` in the `.SemanticModel` folder, change the name on the `partition` line, and save.
3. In Desktop, select **Apply external changes** in the banner. The banner needs the August 2026 release or later, and applying discards anything you haven't saved in Desktop. In an older version, close Desktop before you edit the file, then open the project again.
4. Check the table's rows, and refresh it if it's empty.

To check the result, run `trailsbi diff` on the old and new versions. If the name is all you changed, it says "No changes" and lists this finding as fixed under Health. TrailsBI's Lineage view should show the same visuals and measures using the table as before.

## When to leave it

- **Something outside your control uses the current name.** A working refresh pipeline is worth more than a matching name.
- **You plan to split the table into several partitions.** Then name them by what they hold, such as `Sales 2026` and `Sales 2027`.

## Good to know

- **Publishing can cost more than the rename.** If another table in the model uses incremental refresh, publishing again from Desktop replaces the model and can force a full refresh of the history. Don't publish only for this. Include the new name in your next planned release.
- **Case counts here.** A table `Category` with a partition `category` gets the finding.
- **The rule compares names only.** It doesn't check whether the partition's query loads what the table's name says.
- **TrailsBI reads the project's files.** Partitions that exist only in the published model aren't seen. The finding describes the files, not the service.

## Related rules

- [Large tables should be partitioned](large-tables-should-be-partitioned.md)
- [Object names must not contain special characters](special-chars-in-object-names.md)

## Links

- [Use Tabular Model Definition Language (TMDL) view in Power BI](https://learn.microsoft.com/power-bi/transform-model/desktop-tmdl-view)
- [Edit PBIP files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
- [Enhanced refresh with the Power BI REST API](https://learn.microsoft.com/power-bi/connect-data/asynchronous-refresh)
- [Advanced incremental refresh and real-time data with the XMLA endpoint](https://learn.microsoft.com/power-bi/connect-data/incremental-refresh-xmla)
