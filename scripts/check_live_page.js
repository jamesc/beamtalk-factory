// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Opens the page of a running task in a real browser and checks that
// it changes by itself without disturbing its reader. The service is real, the agent is a stand-in
// (scripts/live_service.py). Needs a built project and Playwright.
//
//   node scripts/check_live_page.js [chromium|firefox|webkit] [directory for pictures]
const { spawn } = require("child_process");
const playwright = require("playwright");
const [, , name = "chromium", pictures] = process.argv;
const port = 4180;
const url = `http://127.0.0.1:${port}/tasks/t-long`;
let failed = 0;
const check = (what, good, more = "") => { if (!good) failed++; console.log(`${good ? "ok  " : "FAIL"} ${what} ${more}`); };

const service = spawn("python3", [`${__dirname}/live_service.py`, port, 40], { stdio: ["pipe", "pipe", "inherit"] });
let said = "";
service.stdout.on("data", (d) => { said += d; });
const until = async (word) => {
  for (let i = 0; i < 2400; i++) {
    if (said.includes(word)) { said = ""; return; }
    if (service.exitCode !== null) throw new Error("the service has ended");
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new Error(`the service never said ${word}`);
};

async function open(browser, options) {
  const page = await browser.newPage(options);
  page.sizes = [];
  page.errors = [];
  page.on("websocket", (w) => w.on("framereceived", (f) => page.sizes.push(f.payload.length)));
  page.on("pageerror", (e) => page.errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") page.errors.push(m.text()); });
  await page.goto(url);
  await page.waitForSelector("[data-phx-main].phx-connected");
  return page;
}
const now = (page) => page.locator("#log ol").evaluate((e) => e.lastElementChild.id);
// The menu, and the bar with the way back to the pages above, stay where the page is scrolled to.
const stay = async (page, where) => {
  await page.evaluate(() => scrollTo(0, 0));
  const top = await page.evaluate(() => Math.min(...[...document.querySelectorAll(".crumbs, .crumbs *")].map((e) => e.getBoundingClientRect()).filter((r) => r.height).map((r) => r.top)));
  check(`the bar begins at the top on ${where}`, top === 0, `${top} px`);
  await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
  await page.waitForTimeout(300);
  const at = await page.evaluate(() => ["nav a", "nav a:last-of-type", ".crumbs a"].map((s) => {
    const all = [...document.querySelectorAll(s)].map((e) => e.getBoundingClientRect()).filter((r) => r.height);
    return all.length > 0 && all.every((r) => r.top >= 0 && r.bottom <= innerHeight && document.elementFromPoint(r.x + 5, r.y + r.height / 2)?.closest("nav, .crumbs"));
  }));
  check(`the menu and the way back stay in view on ${where}`, at.every(Boolean), at.join());
};
const picture = async (page, what) => { if (pictures) await page.screenshot({ path: `${pictures}/${what}.png` }); };

(async () => {
  await until("ready");
  const browser = await playwright[name].launch();
  const page = await open(browser, { viewport: { width: 1200, height: 900 } });
  const box = page.locator("details", { hasText: "What the other stages said" });
  const long = page.locator(".history details").first();
  await box.locator("summary").click();
  await long.locator("summary").click();
  // When the log comes, the browser moves the page along so that what is below it stays in its place.
  await page.waitForSelector("#log li");
  await page.evaluate(() => { window.mark = 1; scrollTo(0, 300); });
  const before = await now(page);
  await page.waitForTimeout(3500);
  check("it changes by itself", (await now(page)) !== before);
  check("what is open stays open", (await box.evaluate((e) => e.open)) && (await long.evaluate((e) => e.open)));
  check("it stays where it was scrolled to", (await page.evaluate(() => scrollY)) === 300);
  await long.locator("summary").click();
  await page.waitForTimeout(2500);
  check("what is closed stays closed", !(await long.evaluate((e) => e.open)));
  const usual = page.sizes.slice(1).sort((a, b) => a - b)[Math.floor(page.sizes.length / 2)];
  check("a usual update is small", usual < 5000, `${usual} bytes, the first ${page.sizes[0]}`);
  await page.evaluate(() => scrollTo(0, 0));
  await picture(page, "computer");

  // The log follows, until one scrolls up in it.
  const log = page.locator("#log ol");
  const toEnd = () => log.evaluate((e) => Math.round(e.scrollHeight - e.scrollTop - e.clientHeight));
  check("the log shows the newest line", (await toEnd()) < 2, `${await toEnd()} px above it`);
  check("text of the agent is no HTML", (await log.locator("b").count()) === 0 && (await log.innerText()).includes("<b>ok</b>"));
  check("what a file has in it is not shown", !(await page.content()).includes("NOT SHOWN"));
  check("what is under way is said once", !(await page.isVisible(".inlog")));
  const topOfLog = () => log.evaluate((e) => Math.round(e.getBoundingClientRect().top + scrollY));
  const place = await topOfLog();
  await log.hover();
  await page.mouse.wheel(0, -260);
  await page.waitForTimeout(300);
  // Unfolds what is in view, and then follows with the eye the first line that one can see whole.
  const seen = () => log.evaluate((e) => {
    const box = e.getBoundingClientRect();
    const all = [...e.children].map((c) => [c.id, Math.round(c.getBoundingClientRect().top - box.top)]);
    return all.find(([, top]) => top >= 0).join(" at ");
  });
  const reading = await seen();
  const newest = await now(page);
  await page.waitForTimeout(4000);
  check("what one reads in the log stays where it is", (await seen()) === reading, `${reading}, ${await seen()}`);
  check("while new lines come", (await now(page)) !== newest);
  check("the log itself stays in its place", (await topOfLog()) === place, `${place}, ${await topOfLog()}`);
  check("above it is what is under way", await page.isVisible(".inlog"));
  await picture(page, "scrolled-up");
  await log.locator("details").first().evaluate((e) => { e.open = true; });
  await page.waitForTimeout(1500);
  check("an output that is unfolded stays so", await log.locator("details").first().evaluate((e) => e.open));
  await page.click("text='Larger'");
  await page.waitForTimeout(1500);
  check("it stays larger", (await log.evaluate((e) => e.clientHeight)) > 600 && await page.isVisible("text='Smaller'") && !(await page.isVisible("text='Larger'")));
  await page.click("text='Smaller'");
  await page.click("text='To the newest'");
  await page.waitForTimeout(1500);
  check("it goes back to the newest line and follows", (await toEnd()) < 2 && !(await page.isVisible("text='To the newest'")));
  await page.evaluate(() => scrollTo(0, 300));
  const { moved, went } = await page.evaluate(() => {
    const seen = [...document.querySelectorAll("nav, h1, h2, summary, button, main p, .text, .md, .history li, aside")];
    const places = () => seen.map((e) => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(Math.round).join(); });
    // The log scrolls, and has buttons, only with the switch.
    document.querySelector(".log").remove();
    scrollTo(0, 300);
    const with_ = places();
    const around = [...document.querySelectorAll(".piece, [data-phx-main]")];
    const back = around.map((e) => {
      const inner = [...e.childNodes];
      const place = document.createComment("");
      e.replaceWith(place, ...inner);
      return [e, place, inner];
    });
    // A browser may scroll by itself when what one sees is put elsewhere.
    const went = scrollY;
    scrollTo(0, 300);
    const without = places();
    for (const [e, place, inner] of back.reverse()) { place.replaceWith(e); e.append(...inner); }
    return { went, moved: seen.filter((e, n) => with_[n] !== without[n]).map((e) => { const n = seen.indexOf(e); return `${with_[n]} -> ${without[n]} ${e.outerHTML.slice(0, 80)}`; }) };
  });
  check("it looks as without the switch", moved.length === 0, `${moved.slice(0, 3).join("\n")} it had scrolled from 300 to ${went}`);

  // This task has more lines than are shown, so the oldest drops out for the one that comes.
  const lines = page.locator(".history li li");
  const opened = page.locator(".history details[open]");
  const third = page.locator(".history details").nth(2);
  await third.locator("summary").click();
  const read = await opened.locator("xpath=ancestor::li[1]").getAttribute("id");
  const oldest = await lines.first().getAttribute("id");
  page.sizes = [];
  const began = Date.now();
  await page.click("text='Pause after this stage'");
  await page.waitForSelector("text=Don't pause after this stage");
  check("a click arrives without a new page", await page.evaluate(() => window.mark === 1), `${Date.now() - began} ms`);
  await page.waitForSelector("text=Asked it to pause after this stage");
  const reads = await opened.locator("xpath=ancestor::li[1]").evaluateAll((all) => all.map((e) => e.id).join());
  check("what is unfolded in the history stays so when lines drop out", reads === read && (await lines.first().getAttribute("id")) !== oldest, `${read}, ${reads}`);
  check("a new line in the history is small", Math.max(...page.sizes) < 15000, `${Math.max(...page.sizes)} bytes`);
  await page.click("text=Don't pause after this stage");
  await page.waitForSelector("text='Pause after this stage'");

  await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
  service.stdin.write("kill\n");
  await until("killed");
  await page.waitForSelector(".offline", { state: "visible" });
  const inView = () => page.evaluate(() => {
    const at = document.querySelector(".offline").getBoundingClientRect();
    return scrollY > 0 && at.top >= 0 && at.bottom <= innerHeight;
  });
  check("without a connection it says so, also when one has scrolled", await inView());
  await picture(page, "not-connected");
  service.stdin.write("start\n");
  await until("ready");
  await page.waitForSelector(".offline", { state: "hidden", timeout: 60000 });
  await page.waitForSelector("#log li");
  const after = await now(page);
  await page.waitForTimeout(2500);
  check("after a restart of the service it goes on", (await now(page)) !== after);

  await page.click("text='Add an instruction …'");
  await page.fill("textarea", "Look at the clock too.");
  await page.click("main button[type=submit]");
  await page.waitForSelector("text=Look at the clock too.");
  check("the other forms work", page.url().startsWith(url), page.url());
  await stay(page, "a task");
  await page.click("text='Full log and tokens'");
  await page.waitForURL("**/journal");
  await stay(page, "the full log");
  await page.click(".crumbs li.up a");
  await page.waitForSelector("[data-phx-main].phx-connected");
  check("so do links, and the way back", page.url().startsWith(url), page.url());

  // All that the agent did, on a page of its own that follows it.
  await page.click("text='Open the session of foreman'");
  await page.waitForSelector("[data-phx-main].phx-connected");
  await page.waitForSelector("#log li");
  const first = await now(page);
  await page.waitForTimeout(3000);
  check("the session of the agent goes on", (await now(page)) !== first, `${first}, ${await now(page)}`);
  check("and shows its newest entry", (await toEnd()) < 2, `${await toEnd()} px above it`);
  check("what a program printed is no HTML there", (await log.innerText()).includes("<b>ok</b>"));
  await log.locator("details").first().evaluate((e) => { e.open = true; });
  await page.waitForTimeout(1500);
  check("what is unfolded there stays so", await log.locator("details").first().evaluate((e) => e.open));
  await stay(page, "a session");
  await picture(page, "agent");
  await page.click("text='Search, or read from the start'");
  await page.fill("input[type=search]", "just test 1");
  await page.click("main button[type=submit]");
  // WebKit goes on before the page of the results is there.
  await page.waitForURL(/[?&]q=just/);
  check("a text is found", (await page.innerText("main")).includes("have “just test 1” in them"));

  const { defaultBrowserType, isMobile, ...phone } = playwright.devices["iPhone 13"];
  const small = await open(browser, name === "firefox" ? phone : { ...phone, isMobile });
  await small.waitForTimeout(1500);
  const wide = await small.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  check("it fits a phone", wide <= 0, `${wide} px too wide`);
  await stay(small, "a phone");
  await picture(small, "phone");
  await small.click("text='Open the session of foreman'");
  await small.waitForSelector("[data-phx-main].phx-connected");
  const broad = await small.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  check("so does the session of the agent", broad <= 0, `${broad} px too wide`);
  // Something between the browser and the service doesn't let the connection through.
  const cut = await browser.newPage();
  await cut.routeWebSocket(/live/, (socket) => socket.close());
  await cut.goto(url);
  await cut.waitForSelector(".offline", { state: "visible" });
  check("a page that can't connect says so, and shows the task", (await cut.innerText("h1")).includes("Keep people signed in"));
  const plain = await browser.newPage({ javaScriptEnabled: false });
  await plain.goto(url);
  const loads = plain.waitForEvent("load", { timeout: 15000 }).then(() => true, () => false);
  check("without JavaScript it reloads", await loads);
  check("and shows no line about a connection", !(await plain.locator(".offline").isVisible()));
  const wrong = [...page.errors, ...small.errors].filter((e) => !/WebSocket|ERR_CONNECTION_REFUSED|can.t establish/.test(e));
  check("no errors in the browser", wrong.length === 0, wrong.join("\n"));
  await browser.close();
})().catch((e) => { failed++; console.log("FAIL", e.message); }).finally(() => {
  service.on("exit", () => process.exit(failed ? 1 : 0));
  service.stdin.end();
});
