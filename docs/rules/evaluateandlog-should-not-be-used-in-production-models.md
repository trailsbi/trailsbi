# The EVALUATEANDLOG function should not be used in production models

A formula still contains EVALUATEANDLOG, a debugging function. It doesn't change the result, but it can slow the formula down in Power BI Desktop.

## What it checks

Formulas that call `EVALUATEANDLOG`, in upper or lower case, in:

- measures
- calculated columns
- calculated tables
- calculation items
- DAX user-defined functions
- dynamic format strings, detail rows expressions and KPIs
- row-level security filters

The name inside a comment or a text doesn't count.

The finding names the object and its table. For a security filter, that's the role and the table it filters. There is no note, and a formula with several calls gives one finding.

## Why it matters

`EVALUATEANDLOG` returns its first argument unchanged and writes the value to a trace event, so you can see the steps inside a calculation. It's the DAX version of a print statement, and it's usually left behind by accident.

**Numbers:** no effect. The formula returns the same result with or without it.

**Speed in Desktop:** the function works fully only there, and it can turn off some of the engine's optimizations. The formula may run slower for you, and timings you take in Desktop can mislead you.

**Speed in the Power BI service:** no effect today. The function only passes its value through. Jeffrey Wang, who introduced the function on his DAX blog, still advises removing it, because it could slow models down if Microsoft turns it on in more places.

**People:** the next person to read the formula has to work out whether the call is needed.

This is a small cleanup, not an emergency.

## Example

Before:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Net Amount])

	measure 'Average Sale per Customer' =
			AVERAGEX(
			    VALUES(Customer[Customer Key]),
			    EVALUATEANDLOG([Total Sales], "per customer")
			)
```

After:

```tmdl
table Sales

	measure 'Total Sales' = SUM(Sales[Net Amount])

	measure 'Average Sale per Customer' =
			AVERAGEX(
			    VALUES(Customer[Customer Key]),
			    [Total Sales]
			)
```

Only the wrapper and its label are gone. The average is the same.

## How to fix it

1. In Power BI Desktop, open the formula:
   - Measure, calculated column or calculated table: select it in the **Data** pane. The formula shows in the formula bar.
   - Calculation item: go to **Model view** and select the item in the **Data** pane.
   - Security filter: on the **Modeling** tab, select **Manage roles**, then the role and the table. Select **Switch to DAX editor** if you don't see the formula.
2. Replace each `EVALUATEANDLOG(...)` with its first argument. Delete the label and the maximum number of rows too, if they are there.
3. If the first argument is a calculation and something follows or precedes the call, keep parentheses around it. Without them the result can change:

   ```dax
   -- Before
   EVALUATEANDLOG([Total Sales] - [Total Cost]) * 0.2

   -- After
   ([Total Sales] - [Total Cost]) * 0.2
   ```

4. If a variable was added only to log something and nothing else in the formula uses it, delete the whole variable.
5. Confirm the formula and check a visual that uses it. The numbers should be the same as before. For a security filter, select **Save**, then use **View as** on the **Modeling** tab to check that the role still sees the same rows.

**Several measures at once:** in **DAX query view**, right-click in the **Data** pane and select **Quick queries** > **Define all measures in this table** or **Define all measures in the model**. Press Ctrl+F to find `EVALUATEANDLOG`, edit the formulas, then select **Update model with changes**.

**In a PBIP project:** save your work in Desktop first. Search the `definition` folder of the `.SemanticModel` folder for `EVALUATEANDLOG`, edit the expressions in the `.tmdl` files and save them. Then select **Apply external changes** in Desktop. In versions before August 2026, close and reopen the project instead. If you edited a calculated column or a calculated table this way, refresh the model too. This search also finds the places the rule doesn't check.

TrailsBI's Lineage view shows which visuals and measures use the field you changed. `trailsbi diff` compares the two versions of the project, so you can confirm that only the wrapper went. Neither calculates the numbers: step 5 does that.

## When to leave it

- You're still debugging the formula. Remove the call before you publish or merge.
- The file is a demo or training model that shows how the function works.

## Good to know

- **You can debug without changing the model.** In **DAX query view**, right-click the measure and select **Quick queries** > **Define and evaluate**. Add `EVALUATEANDLOG` to the copy of the formula in the query. The measure in the model stays clean as long as you don't select **Update model**.
- **The result doesn't show the log.** To read it, use SQL Server Profiler, DAX Studio's EvaluateAndLog trace or the DAX Debug Output tool. If you see a notice that the function wasn't executed due to optimization, the engine skipped the logging. The result is still right.

## Related rules

- [Measures should not be direct references of other measures](measures-should-not-be-direct-references-of-other-measures.md)

## Links

- [EVALUATEANDLOG function (DAX)](https://learn.microsoft.com/dax/evaluateandlog-function-dax)
- [DAX query view](https://learn.microsoft.com/power-bi/transform-model/dax-query-view)
- [Using the EvaluateAndLog Trace (DAX Studio)](https://daxstudio.org/docs/tutorials/evaluateandlog-trace/)
- [Introduce the DAX EvaluateAndLog Function (Jeffrey Wang)](https://pbidax.wordpress.com/2022/08/16/introduce-the-dax-evaluateandlog-function/)
