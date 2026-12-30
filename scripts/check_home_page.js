// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Opens the home page in a real browser, with FACTORY_LIVE_PAGES=yes, and checks that it changes by
// itself, that nothing moves while somebody looks at it, and that no words are lost. The service is
// real, the tasks are made up and the agent is a stand-in (scripts/live_home.py). Needs a built
// project and Playwright.
//
//   node scripts/check_home_page.js [chromium|firefox|webkit] [directory for pictures]
const { spawn } = require("child_process");
const playwright = require("playwright");
const [, , name = "chromium", pictures] = process.argv;
const port = 4181;
const url = `http://127.0.0.1:${port}/`;
let failed = 0;
const check = (what, good, more = "") => { if (!good) failed++; console.log(`${good ? "ok  " : "FAIL"} ${what} ${good ? "" : more}`); };

const service = spawn("python3", [`${__dirname}/live_home.py`, port, "tasks"], { stdio: ["pipe", "pipe", "inherit"] });
let said = "";
service.stdout.on("data", (d) => { said += d; });
const until = async (word) => {
  for (let i = 0; i < 4800; i++) {
    if (said.includes(word)) { said = ""; return; }
    if (service.exitCode !== null) throw new Error("the service has ended");
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new Error(`the service never said ${word}`);
};
const tell = async (command, word) => { service.stdin.write(command + "\n"); if (word) await until(word); };

const connected = (page) => page.waitForSelector("[data-phx-main].phx-connected");
const errors = [];
async function open(browser, options = {}) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, ...options });
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(url);
  await connected(page);
  return page;
}
const { defaultBrowserType, isMobile, ...iphone } = playwright.devices["iPhone 13"];
const phone = name === "firefox" ? iphone : { ...iphone, isMobile };
// Where everything is that one can tap, but for the button for what is new.
const places = (page) => page.evaluate(() => [...document.querySelectorAll("main a, main li, main h2, nav a")]
  .filter((e) => e.checkVisibility())
  .map((e) => { const r = e.getBoundingClientRect(); return [e.id || e.getAttribute("href") || e.tagName, r.x, r.y, r.height].map((v) => typeof v === "number" ? Math.round(v) : v).join(" "); }));
const stays = (what, before, after) => check(what, before.join("\n") === after.join("\n"),
  before.map((b, n) => (b === after[n] ? "" : `\n  ${b} -> ${after[n]}`)).join(""));
const news = (page) => page.locator("#home-top button");
const come = (page, text) => news(page).filter({ hasText: text }).waitFor();
const heading = (page, text) => page.locator("h1", { hasText: text }).waitFor();
const picture = async (page, what) => { if (pictures) await page.screenshot({ path: `${pictures}/home-${what}.png` }); };

(async () => {
  await until("ready");
  const browser = await playwright[name].launch();
  const page = await open(browser);
  const small = await open(browser, phone);
  const working = page.locator("#task-t-2 .now code");
  await working.waitFor();
  await page.evaluate(() => { window.mark = 1; });
  await small.evaluate(() => scrollTo(0, 200));

  // Live, and still.
  let was = await places(page);
  let wasSmall = await places(small);
  const first = await working.innerText();
  await page.waitForTimeout(2500);
  check("it says what an agent does now", (await working.innerText()) !== first);
  stays("and nothing moves", was, await places(page));
  await tell("end t-3");
  await come(page, "Show 1 new question");
  await come(small, "Show 1 new question");
  check("a new question is in the heading at once", (await page.innerText("h1")) === "2 things need you");
  stays("nothing has moved for it", was, await places(page));
  stays("also on a phone", wasSmall, await places(small));
  const at = await news(small).evaluate((e) => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom < innerHeight && r.height >= 40 && r.right <= innerWidth; });
  check("the button is in view on a phone that is scrolled", at);
  check("and the page is no wider for it", (await small.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
  await picture(page, "new-question");
  await picture(small, "new-question-phone");
  await news(page).click();
  await page.waitForSelector(".others a:has-text('Is the plan right?')");
  check("the button shows it, and is gone", (await news(page).count()) === 0);

  // Answered on another device.
  was = await places(page);
  const other = await open(browser);
  await other.click(".ask a");
  await other.waitForURL("**/inbox?q=t-1*");
  await other.fill("textarea", "yes");
  await other.click("main form button[type=submit]");
  await page.waitForSelector(".ask.gone");
  stays("a question that is answered elsewhere keeps its place", was, await places(page));
  await heading(page, "1 thing needs you");
  await come(page, /Show/);
  // As when one comes back to the tab, or unlocks the phone.
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await page.waitForSelector(".ask.gone", { state: "detached" });
  check("who comes back to the page sees all in its place", (await news(page).count()) === 0 && (await page.locator("#task-t-1").count()) === 1);

  was = await places(page);
  await tell("end t-4");
  await page.waitForSelector("#home-tasks #task-t-4 .now:has-text('Done')");
  check("a task that ends says so in its row", true);
  stays("which stays where it is", was.slice(0, 8), (await places(page)).slice(0, 8));

  // Nobody has touched the page for a minute.
  const idle = await browser.newPage();
  await idle.clock.install();
  await idle.goto(url);
  await connected(idle);
  await tell("end t-2");
  await idle.locator("#task-t-2 .stage", { hasText: "verify" }).waitFor();
  await tell("end t-2");
  await come(idle, /Show/);
  await idle.clock.fastForward(61000);
  await idle.waitForFunction(() => !document.querySelector("#home-top button"));
  check("after a minute without a touch it shows what is new", true);
  await idle.close();

  // Without a connection.
  await page.evaluate(() => scrollTo(0, 100));
  await tell("kill", "killed");
  await page.waitForSelector(".offline", { state: "visible" });
  check("without a connection it says so", (await page.locator(".offline").boundingBox()).y >= 0);
  await tell("start", "ready");
  await page.waitForSelector(".offline", { state: "hidden", timeout: 60000 });
  const later = page.locator("#home-tasks .now code").first();
  await later.waitFor({ timeout: 60000 });
  const then = await later.innerText();
  await page.waitForTimeout(2500);
  check("after a restart it catches up and goes on", (await later.innerText()) !== then);
  check("it fits a phone", (await small.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);

  const plain = await browser.newPage({ javaScriptEnabled: false });
  await plain.goto(url);
  check("without a script all is there, and it is loaded again", (await plain.content()).includes('http-equiv="refresh"') && await plain.isVisible("#home-tasks li"));

  // Its scripts don't load.
  for (const lost of ["**/live/*.js", "**/live/phoenix_live_view*.js"]) {
    const bare = await browser.newPage();
    await bare.route(lost, (route) => route.fulfill({ status: 500, body: "" }));
    await bare.goto(url);
    const note = bare.locator(".unscripted");
    const before = await places(bare);
    check("a page without its scripts says nothing at first", !(await note.isVisible()));
    await note.waitFor({ timeout: 10000 });
    check("and then that it doesn't update", (await note.innerText()).includes("doesn't update by itself"));
    stays("over the page, so nothing moves", before, await places(bare));
    await bare.setViewportSize({ width: 390, height: 664 });
    await bare.evaluate(() => scrollTo(0, document.body.scrollHeight));
    const free = await bare.evaluate(() => {
      const at = document.querySelector(".unscripted").getBoundingClientRect();
      const ends = [...document.querySelectorAll("main li, main p")].map((e) => e.getBoundingClientRect().bottom);
      return [at.top - Math.max(...ends), document.querySelector("nav").getBoundingClientRect().top - at.bottom];
    });
    check("nor does it hide the end of the page or the way to the others, on a phone", free.every((n) => n >= 0), free);
    await picture(bare, "without-scripts-phone");
    await bare.setViewportSize({ width: 1280, height: 800 });
    await picture(bare, "without-scripts");
    await bare.close();
  }
  check("a page with them never says it", !(await page.isVisible(".unscripted")));
  await plain.waitForTimeout(6000);
  check("nor one that loads itself again", !(await plain.isVisible(".unscripted")));

  // The first task.
  // An open page loads itself again after a restart, which may be just when it goes elsewhere.
  await page.goto("about:blank");
  await tell("show missing", "ready");
  const field = "#first-task textarea";
  await page.goto(url);
  await connected(page);
  check("a missing key is named", (await page.locator(".checks .missing").innerText()).includes("HOME_CHECK_TRACKER_KEY"));
  await picture(page, "first");
  await page.fill(field, "Mend the clock");
  await tell("kill", "killed");
  // Not before it has noticed, or the next line is true at once.
  await page.waitForSelector(".offline", { state: "visible" });
  await tell("start", "ready");
  await page.waitForSelector(".offline", { state: "hidden", timeout: 60000 });
  await connected(page);
  check("what is typed is there after a restart", (await page.inputValue(field)) === "Mend the clock");
  await other.goto(url);
  await other.fill(field, "Another one");
  await other.click("#first-task button");
  await other.waitForURL("**/tasks/**");
  await come(page, /Show/);
  await page.focus(field);
  await news(page).click();
  await page.waitForSelector("#home-tasks li");
  check("also when there is a first task from elsewhere", (await page.isVisible(field)) && (await page.inputValue(field)) === "Mend the clock");
  await page.click("#first-task button");
  await page.waitForURL("**/tasks/**");
  await page.goto(url);
  await connected(page);
  await page.waitForTimeout(500);
  check("once it is sent the field is gone", !(await page.isVisible(field)) && (await page.locator("#home-tasks li").count()) === 2);

  // What the browsers say of a request that the service, killed above, didn't answer.
  const wrong = errors.filter((e) => !/WebSocket|ERR_CONNECTION_REFUSED|Could not connect|Connection terminated unexpectedly|can.t establish/.test(e));
  check("no errors in the browser", wrong.length === 0, wrong.join("\n"));
  await browser.close();
})().catch((e) => { failed++; console.log("FAIL", e.message); }).finally(() => {
  service.on("exit", () => process.exit(failed ? 1 : 0));
  service.stdin.end();
});
