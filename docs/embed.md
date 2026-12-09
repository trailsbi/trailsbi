# Show it in Power BI

`--embed` shows the same views inside a Power BI report. It writes them into the semantic model as a hidden table, and adds a page with the TrailsBI visual to the report.

## Set it up

1. Close the project in Power BI Desktop.
2. Look for passwords first: [anyone who can open the report can read what is in the table](#before-you-embed).

   ```
   trailsbi scan "D:\Reports\Sales"
   ```

3. Embed it:

   ```
   trailsbi lineage "D:\Reports\Sales" --embed
   ```

4. Open the project and refresh (**Home > Refresh**), so the new table loads.
5. Go to the **TrailsBI** page. It's hidden in view mode, and the visual on it is already set up. The visual is saved inside the report, so there is nothing to import.

The HTML page is written only when you add `-o` or `--open`.

## When something changes

Run `--embed` again, then refresh. It replaces the table, even if you renamed it, and never adds a second one. It keeps the TrailsBI page as you left it, and brings the visual up to date. TrailsBI leaves its own table, page and visual out of the analysis.

## What it changes in the project

`--embed` is the only thing in TrailsBI that changes a project's files:

| Where | What |
|---|---|
| The semantic model | The table `TrailsBI`: one `.tmdl` file and one line in `model.tmdl`, or one table in `model.bim` |
| The report | The TrailsBI page (one folder, and its entry in `pages.json`), the visual in `CustomVisuals`, and its entry in `report.json` |

To take it out again, delete the page and the table in Power BI Desktop.

## Reports in the older format

The page needs a report in the PBIR format, the default for Power BI projects since 2025. For an older one, `--embed` writes the table and says so. Add the visual yourself:

1. In the Visualizations pane choose **... > Get more visuals** and add **TrailsBI** from AppSource. Or download `TrailsBI.pbiviz` from its [latest release](https://github.com/trailsbi/trailsbi-visual/releases/latest) and import it with **... > Import a visual from a file**.
2. Add it to a page.
3. In the Data pane, right-click and turn on **View hidden**, then drag **TrailsBI > Chunk** onto the visual.

## Before you embed

- The table holds the model's names, DAX and data source addresses, and what someone typed into the project, such as a password. A hidden page isn't a protected one: treat the table as readable by anyone who can open the report.
- In the Power BI service, a visual that isn't from AppSource needs the tenant setting that allows visuals created with the Power BI SDK, unless your admin adds it as an organizational visual.
- It works on one report at a time, and not with `--split`.
