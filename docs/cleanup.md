# Leave pages out

Power BI projects collect throwaway work: test pages, copies of pages, scratch reports and debug visuals. Cleanup leaves them out of the whole analysis, so every view covers only what is real.

Tables, columns and measures that only the left-out items used then show in Health as unused.

## Mark what to leave out

1. Open the page, go to **Reports** and click **Cleanup**.
2. Choose **Leave marked** to leave out what you mark, or **Keep marked** to keep only what you mark, for when four pages are live and everything else is a test.
3. Mark reports, pages and visuals with their boxes, by clicking visuals on the page layout, or in **List view**, which has all of them with a search box. Each report and visual has its box after the word **Leave** (or **Keep**), and each page has a box. A marked box shows a red cross under **Leave marked** and a green tick under **Keep marked**. Switching between the two inverts the marks, so the same items stay left out.
4. Click **Save filters**. Your browser saves a [filter file](filter-file.md), such as `Sales filter.json`.

Then build again with it:

```
trailsbi lineage "D:\Git\Sales workspace" --filter "Sales filter.json"
```

Add any `-m`, `-r` or `-w` that you built with before.

## What you get

The page has a **Filter** chip in each view's title row. It opens a summary: what was analysed, each rule and what it matched, and everything left out. Cleanup on that page starts from the same marks, so you can change them and save again.

Nothing in the project is changed. A run without `--filter` has everything again.

## What a mark takes with it

- Leaving out a report leaves out its pages, and leaving out a page leaves out its visuals.
- Keeping a visual keeps its page and its report, but not the rest of the page.
- A report with every page left out is left out too.
