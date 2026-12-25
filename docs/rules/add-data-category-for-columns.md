# Add data category for columns

A city, country or coordinate column has no data category, so a map has to guess what its values are and can put them in the wrong place.

## What it checks

Columns that have no data category and look like a place, by name and type:

| Name | Data type |
| --- | --- |
| Contains the word country, city or continent, or its plural | Text |
| Is exactly `Latitude` or `Longitude` | Decimal number or fixed decimal number |

Upper or lower case doesn't matter. `CustomerCity`, `ship_to_city` and `Country Code` count, because the word stands on its own in the name. `Capacity` doesn't.

The finding names the column and its table. It has no note. Hidden columns are listed too.

## Why it matters

The data category tells Power BI what kind of place a value is. Two things use it:

- **Maps.** To draw a place name, a map visual first looks up its coordinates. A code such as `CA` can be California or Canada, and `AL` can be Alabama or Albania. The category helps the lookup choose. Without it, a point can land in the wrong country, with no error.
- **The mobile apps.** The geographic filter, which filters a report to where the reader is, works only on columns marked as geographic.

It doesn't change totals, speed, model size or refresh. If no report has a map and nobody uses the geographic filter, this finding is low priority.

## Example

Before:

```tmdl
table Store

	column City
		dataType: string
		summarizeBy: none
		sourceColumn: City

	column Country
		dataType: string
		summarizeBy: none
		sourceColumn: Country

	column Latitude
		dataType: double
		summarizeBy: none
		sourceColumn: Latitude

	column Longitude
		dataType: double
		summarizeBy: none
		sourceColumn: Longitude
```

After:

```tmdl
table Store

	column City
		dataType: string
		summarizeBy: none
		dataCategory: City
		sourceColumn: City

	column Country
		dataType: string
		summarizeBy: none
		dataCategory: Country
		sourceColumn: Country

	column Latitude
		dataType: double
		summarizeBy: none
		dataCategory: Latitude
		sourceColumn: Latitude

	column Longitude
		dataType: double
		summarizeBy: none
		dataCategory: Longitude
		sourceColumn: Longitude
```

Each column now has a `dataCategory`. Nothing else changed.

## How to fix it

**If your readers use the geographic filter in the mobile apps, read this first.** It stops working when two columns in the model have the same category, for example a customer city and a store city that are both **City**. In that case, set each category on one column only and leave the others as they are.

1. Look at the values, not only the name. A column called `City` that holds `Southampton, New York` is not a plain city: split it into city and state columns, or use the **Place** category, which is meant for a whole address or place in one column.
2. In **Table view** or **Report view**, select the column in the **Data** pane.
3. On the **Column tools** tab, open **Data category** and choose the one that fits the values.
4. Open the reports that have a map with this column and check that the points are where they should be. They can move, because the lookup now has more to go on.

In a PBIP project you can add the property to the column in the table's `.tmdl` file, under `definition/tables`:

| Values | Property |
| --- | --- |
| Cities | `dataCategory: City` |
| Countries or regions, as names or codes | `dataCategory: Country` |
| Continents | `dataCategory: Continent` |
| Coordinates | `dataCategory: Latitude`, `dataCategory: Longitude` |
| States or provinces | `dataCategory: StateOrProvince` |

If the project is open in Desktop, save it there before you edit the file, then select **Apply external changes** in the banner that appears. This needs the August 2026 release or later; in an older one, close the project and open it again. Applying the changes discards unsaved work in Desktop.

TrailsBI's Lineage view shows which visuals use the column, so you know which maps to check. `trailsbi diff` shows the category as a changed property between two versions of the project.

### If places are still wrong

A category doesn't make an ambiguous name clear. There is a Southampton in England and others in the United States. Add the state and country columns to the map's **Location** field too, each with its own category, or use latitude and longitude.

## When to leave it

- **The column isn't a place.** `Country Manager` holds people and `City Tier` holds labels, but their names contain the word. A geographic category there would be wrong.
- **A second column of the same kind**, when readers depend on the geographic filter in the mobile apps.
- **The column never goes on a map.** Setting the category is harmless and quick, but nobody will notice the difference.

## Good to know

- The rule goes by name, and only by the names above. It doesn't list `State`, `Region`, `Postal Code`, `Address`, `Lat` or `Store Latitude`. Nor does it list names in other languages, or `customercity`, where nothing separates the words. If they go on a map, set their category as well.
- It checks that there is a category, not that it's the right one. A city column marked as a web address isn't listed. `dataCategory: Uncategorized` in the file counts as no category.
- A column whose type isn't written in the model file isn't listed. That can happen with calculated columns.
- `Latitude` and `Longitude` stored as text aren't listed, but maps need them as numbers. Change the type to **Decimal number** first, then set the category.
- [Do not use floating point data types](avoid-floating-point-data-types.md) lists coordinates stored as **Decimal number**. Keep them that way: it's the type Microsoft asks for on maps, and a fixed decimal number has only four decimal places, which is about 11 meters.
- The geographic filter in the mobile apps works only with place names in English.

## Related rules

- [Do not use floating point data types](avoid-floating-point-data-types.md)
- [Do not summarize numeric columns](numeric-column-summarize-by.md)

## Links

- [Data categorization in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-data-categorization)
- [Tips and tricks for maps](https://learn.microsoft.com/power-bi/visuals/power-bi-map-tips-and-tricks)
- [Set geographic filters in Power BI Desktop](https://learn.microsoft.com/power-bi/transform-model/desktop-mobile-geofiltering)
- [Edit Power BI Desktop project files outside Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-external-editing)
