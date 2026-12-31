// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Stops the service for half a minute while pages are open in a real browser, and starts it again.
// They have to stay, say that they are not connected, and go on by themselves. The service is real,
// the agent is a stand-in (scripts/live_home.py). Needs a built project and Playwright.
//
//   node scripts/check_restart.js [chromium|firefox|webkit] [directory for pictures]
const { spawn } = require("child_process");
const playwright = require("playwright");
const [, , name = "chromium", pictures] = process.argv;
const port = 4183;
const url = `http://127.0.0.1:${port}`;
const downMs = 30000;
let failed = 0;
const check = (what, good, more = "") => { if (!good) failed++; console.log(`${good ? "ok  " : "FAIL"} ${what} ${more}`); };

const service = spawn("python3", [`${__dirname}/live_home.py`, port, "asks"], { stdio: ["pipe", "pipe", "inherit"] });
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
const tell = (command, answer) => { service.stdin.write(`${command}\n`); return until(answer); };

(async () => {
  await until("ready");
  const browser = await playwright[name].launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: pictures ? 2 : 1 });
  // The notice of a page that has a connection, and that of one that loads itself again.
  const pages = [["the task", "/tasks/t-1", ".offline"], ["the question", "/inbox?q=t-1%3A", ".offline"], ["the list", "/issues", "#not-connected"]];
  const open = [];
  for (const [what, path, notice] of pages) {
    const page = await context.newPage();
    if (what === "the question") {
      await page.goto(`${url}/inbox`);
      await page.click('.row[href*="q=t-1%3A"]');
    } else await page.goto(url + path);
    if (notice === ".offline") await page.waitForSelector("[data-phx-main].phx-connected");
    await page.evaluate(() => { window.mark = 1; });
    open.push({ what, page, notice, heading: await page.innerText("h1 >> nth=0"), address: page.url() });
  }
  // The words that the notice lies on.
  const under = (notice) => {
    const at = document.querySelector(notice).getBoundingClientRect();
    return [...document.querySelectorAll("nav *, main *")]
      .filter((e) => !e.closest(notice) && [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) && e.checkVisibility())
      .filter((e) => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && r.top < at.bottom && r.bottom > at.top && r.left < at.right && r.right > at.left; })
      .map((e) => e.textContent.trim().slice(0, 40));
  };
  const isSame = (page) => page.evaluate(() => window.mark === 1).catch(() => false);
  const question = open[1].page;
  await question.fill("textarea[name=words]", "Yes, but keep the old one.");

  await tell("stop", "stopped");
  const since = Date.now();
  await new Promise((r) => setTimeout(r, downMs));
  for (const { what, page, notice, heading, address } of open) {
    check(`after ${downMs / 1000} s without the service ${what} is still there`, (await isSame(page)) && page.url() === address && (await page.innerText("h1 >> nth=0")) === heading, page.url());
    check("and says that it is not connected", await page.locator(notice).isVisible());
    for (const [size, width] of [["computer", 1280], ["phone", 390]]) {
      await page.setViewportSize({ width, height: 800 });
      await page.evaluate(() => scrollTo(0, 0));
      const hidden = await page.evaluate(under, notice);
      check(`and hides nothing on a ${size}`, hidden.length === 0, hidden.join(", "));
      if (pictures) await page.screenshot({ path: `${pictures}/${what.split(" ").pop()}-${size}.png` });
    }
    await page.setViewportSize({ width: 1280, height: 800 });
  }

  // As a proxy answers while the service starts.
  const task = open[0].page;
  await task.route("**/tasks/t-1", (r) => r.fulfill({ status: 502, body: "Bad gateway" }));
  await tell("start", "ready");
  const back = Date.now();
  for (const { what, page, notice, heading } of open.slice(1)) {
    await page.waitForFunction(() => window.mark !== 1, null, { timeout: 30000 });
    if (notice === ".offline") await page.waitForSelector("[data-phx-main].phx-connected");
    check(`${what} goes on by itself`, (await page.locator(notice).isHidden()) && (await page.innerText("h1 >> nth=0")) === heading, `after ${Date.now() - back} ms, ${back - since} ms without the service`);
  }
  check("what was typed is there, for the same question", (await question.inputValue("textarea[name=words]")) === "Yes, but keep the old one." && (await question.inputValue("[name=key]")).startsWith("t-1:"));
  check("while a proxy says that there is no service, the page stays", (await isSame(task)) && (await task.locator(".offline").isVisible()));
  await task.unroute("**/tasks/t-1");
  await task.waitForFunction(() => window.mark !== 1, null, { timeout: 30000 });
  await task.waitForSelector("[data-phx-main].phx-connected");
  check("and goes on after that", (await task.locator(".offline").isHidden()) && (await task.innerText("h1 >> nth=0")) === open[0].heading);
  await browser.close();
})().catch((e) => { failed++; console.log("FAIL", e.message); }).finally(() => {
  service.on("exit", () => process.exit(failed ? 1 : 0));
  service.stdin.end();
});
