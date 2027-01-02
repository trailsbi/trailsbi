// Opens generated pages in Chromium, goes through every view and fails on any script error.
// Usage: node tools/smoke_page.js page1.html [page2.html ...]
// Needs Playwright: npm install playwright && npx playwright install chromium
"use strict";
const path = require("path");
let chromium;
try { ({ chromium } = require("playwright")); } catch (e) { ({ chromium } = require("playwright-core")); }

async function check(browser, file) {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, acceptDownloads: true });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto("file://" + path.resolve(file));
  await page.waitForTimeout(800);
  const step = async (name, fn) => {
    try { await fn(); await page.waitForTimeout(200); } catch (e) { errors.push(`${name}: ${e.message.split("\n")[0]}`); }
  };
  const ws = await page.$eval('.rail button[data-tab="ws"]', (b) => !b.hidden).catch(() => false);
  if (ws) {                                // a workspace opens on its overview
    await step("workspace card", () => page.click("#wsSvg g.wi.k-model"));
    await step("workspace search", async () => { await page.fill("#q", "a"); await page.press("#q", "Enter"); await page.press("#q", "Escape"); });
    await step("item filter", async () => {           // the kinds sit in the Filters line under the title row
      await page.click("#fltBtn");
      await page.click('#wsTypes button[data-k="report"]');
      await page.click("#wsTypes .t-all");
      await page.click("#fltBtn");
    });
    await step("scope menu", async () => {
      await page.click("#scopeBtn");
      await page.fill("#scopeFind", "a");
      await page.click("#scopeNone");
      await page.fill("#scopeFind", "");
      await page.click("#scopeAll");
      await page.press("#scopeFind", "Escape");
    });
    await step("open in lineage", () => page.click('#wsSvg g.wi.focus g.act[data-act="lineage"]'));
    await step("select all again", async () => { await page.click("#scopeBtn"); await page.click("#scopeAll"); await page.click("body"); });
    await step("open lineage", () => page.click('.rail button[data-tab="graph"]'));
  }
  // Settings (30 Dec): the view's gear opens its page; Appearance is a page of its own; back to the view.
  await step("settings", async () => {
    await page.click("#setBtn");
    await page.click('label.tb-setrow:has(#optUnused)'); await page.click('label.tb-setrow:has(#optUnused)');
    await page.click('#setNav [data-set="appearance"]');
    for (const v of ["dark", "light", "system"]) await page.click(`label.tb-pick__item:has(input[name="setTheme"][value="${v}"])`);
    for (const v of ["mono", "colour"]) await page.click(`label.tb-pick__item:has(input[name="setIcons"][value="${v}"])`);
    await page.click("#setBackTo");
  });
  await step("select a card", () => page.click("#svg g.n"));
  await step("density", async () => { await page.click("#dDetailed"); await page.click("#dCompact"); });
  await step("fit", () => page.click("#zFit"));
  // View headers (1 Jan 2027): Filters opens the line of kinds under the title row; the map's zoom is a slider.
  await step("filters line", async () => {
    await page.click("#fltBtn");
    await page.click('#types button:not(.t-all)');
    await page.click("#types .t-all");
    await page.click("#fltBtn");
  });
  const slide = (sel, v) => page.$eval(sel, (el, v) => { el.value = v; el.dispatchEvent(new Event("input", { bubbles: true })); }, v);
  await step("zoom slider", async () => { await slide("#zSlider", "60"); await page.click("#zIn"); await page.click("#zOut"); });
  await step("search", async () => { await page.fill("#q", "a"); await page.press("#q", "Enter"); await page.press("#q", "Escape"); });
  await step("graph view", async () => {
    await page.click("#lnGraph"); await page.waitForTimeout(800);
    await page.mouse.move(700, 500); await page.mouse.wheel(0, -300);
    // Local is a toggle button in the Graph toolbar (2 Jan 2027); its steps work only while it is on.
    await page.click("#gLocal"); await page.click('#gDepthSeg button[data-depth="1"]'); await page.click("#gLocal");
    await page.click("#zFit"); await page.click("#lnMap");
  });
  await step("dock toolbar", async () => {
    await page.click("#mapTools .mt-dock");
    await page.waitForSelector("#mapDockPop:not([hidden])");
    await page.click('#mapDockPop [data-dock-at="bottom"]');
    await page.click("#mapTools .mt-dock");
    await page.click('#mapDockPop [data-dock-at="center"]');
  });
  await step("copy summary menu", async () => {
    await page.click('.rail button[data-tab="sum"]');
    await page.click("#sumActs .sum-more");
    await page.waitForSelector("#sumMenu:not([hidden])");
    await page.click("#viewTitle");
  });
  for (const tab of ["model", "report", "health", "ai", "sum", "graph"].concat(ws ? ["ws"] : [])) {
    await step(`open ${tab}`, () => page.click(`.rail button[data-tab="${tab}"]`));
  }
  if (await page.$("#filterChip:not([hidden])")) {
    await step("filter summary", async () => {
      await page.click("#filterChip");
      await page.click("#filterPop details summary").catch(() => {});
      await page.keyboard.press("Escape");
    });
    await step("filter chip keeps its label when narrow", async () => {
      await page.setViewportSize({ width: 700, height: 420 });
      await page.click('.rail button[data-tab="graph"]');
      const text = (await page.innerText("#filterChip")).trim();
      await page.setViewportSize({ width: 1600, height: 1000 });
      if (!/^Filter/.test(text)) throw new Error(`the chip reads "${text}" at 700px`);
    });
  }
  await step("cleanup", async () => {
    await page.click('.rail button[data-tab="report"]');
    await page.click("#cleanBtn");
    await page.click("#reportDoc .pwrap .cmark");
    await page.click("#cleanModeIn"); await page.click("#cleanModeEx");
    await page.click("#cleanList"); await page.fill("#cleanFind", "a"); await page.keyboard.press("Escape");
    const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#cleanSave")]);
    const text = require("fs").readFileSync(await dl.path(), "utf8");
    const json = JSON.parse(text);
    if (!json.filter || !json.filter.exclude || !(json.filter.exclude.pages || json.filter.exclude.reports)) {
      throw new Error("save: " + text);
    }
    await page.click("#cleanDone");
  });
  await step("a calculated column's findings say so", async () => {
    await page.click('.rail button[data-tab="model"]');
    const found = await page.evaluate(() => {
      const row = Array.from(document.querySelectorAll("#modelDoc .mrow")).find((r) =>
        /^calculated column/.test((r.querySelector(".mt") || {}).textContent || "") && r.querySelector('.mhealth[data-issue="health"]'));
      if (!row) return false;
      row.querySelector('.mhealth[data-issue="health"]').click();
      return true;
    });
    if (!found) return;                      // this page has no calculated column with findings
    const text = await page.innerText("#filterBar");
    if (!/calculated column in table/.test(text)) throw new Error(`the filter bar reads "${text.replace(/\s+/g, " ")}"`);
    await page.click("#filterBar .hclear");
  });
  await step("health row actions", async () => {
    await page.click('.rail button[data-tab="health"]');
    const problem = await page.evaluate(() => {
      const rows = document.querySelectorAll("#healthDoc .hrow");
      if (!rows.length) return "";
      const b = document.querySelector("#healthDoc .hrow .mcodebtn");
      if (b) {
        b.click();
        const pre = b.closest(".hrow").nextElementSibling;
        if (!pre || pre.tagName !== "PRE" || pre.hidden) return "the code did not open";
      }
      const l = document.querySelector("#healthDoc .hrow .mlin");
      if (!l) return "no lineage button";
      l.click();
      return document.getElementById("tab-graph").classList.contains("on") ? "" : "lineage did not open";
    });
    if (problem) throw new Error(problem);
    if (!(await page.$("#healthDoc .hrow"))) throw new Error("no entity rows in Health");
  });
  await step("health by item and search", async () => {
    await page.click('.rail button[data-tab="health"]');
    await page.click("#rvItem");
    const table = await page.$("#healthDoc .htable summary");
    if (table) {
      await table.click();
      await page.waitForSelector("#healthDoc .htable[open] .hfind .mfix", { state: "attached", timeout: 5000 });
    }
    await page.fill("#q", "zzzz no such thing"); await page.waitForTimeout(300);
    if (await page.$("#healthDoc .htable")) throw new Error("the search left tables that don't match");
    await page.press("#q", "Escape"); await page.click("#rvRule");
  });
  await step("summary", async () => {
    await page.click('.rail button[data-tab="sum"]');
    if (!(await page.$("#sumDoc .hstat"))) throw new Error("no figures");
    await page.click("#sumActs .sum-copy");             // one Copy summary split button in the title row
    await page.waitForSelector("#sumActs .sum-copy:has-text('Copied'), #toast", { timeout: 3000 });
  });
  await step("model diagram", async () => {
    await page.click('.rail button[data-tab="model"]');
    await page.click("#mdDiag");
    await page.click("#mdZIn");
    await slide("#mdZSlider", "80");
    await page.click("#mdZOut");
    await page.click("#mdZFit");
    await page.click("#mdDiagram .dfold"); await page.click("#mdDiagram .dfold");
    await page.click("#mdList");
  });
  await step("about", async () => { await page.click("#aboutBtn"); await page.keyboard.press("Escape"); });
  await page.close();
  return errors;
}

(async () => {
  const files = process.argv.slice(2);
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  let failed = 0;
  for (const f of files) {
    const errors = await check(browser, f);
    console.log(`${path.basename(f)}: ${errors.length ? errors.join(" | ") : "ok"}`);
    failed += errors.length ? 1 : 0;
  }
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
