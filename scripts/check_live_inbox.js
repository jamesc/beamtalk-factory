// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Opens the inbox in a real browser, with FACTORY_LIVE_PAGES=yes, and checks above all that what is
// typed is never lost, moved or sent to another question than the one on the screen: while others
// come, while another device answers, and when the connection or the service is gone. The service is
// real, the tasks are made up and the agent is a stand-in (scripts/live_home.py). Needs a built
// project and Playwright.
//
//   node scripts/check_live_inbox.js [chromium|firefox|webkit] [directory for pictures]
const { spawn } = require("child_process");
const playwright = require("playwright");
const [, , name = "chromium", pictures] = process.argv;
const port = 4182;
const url = `http://127.0.0.1:${port}/inbox`;
let failed = 0;
const check = (what, good, more = "") => { if (!good) failed++; console.log(`${good ? "ok  " : "FAIL"} ${what} ${good ? "" : more}`); };

const service = spawn("python3", [`${__dirname}/live_home.py`, port, "asks"], { stdio: ["pipe", "pipe", "inherit"] });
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
async function open(browser, options = {}, to = url) {
  // A device of its own, with its own cookies.
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, ...options });
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(to);
  await connected(page);
  return page;
}
const { defaultBrowserType, isMobile, ...iphone } = playwright.devices["iPhone 13"];
const phone = name === "firefox" ? iphone : { ...iphone, isMobile };
const field = "textarea[name=words]";
const typed = (page) => page.inputValue(field);
const task = async (page) => (await page.getAttribute("[name=key]", "value")).split(":")[0];
const news = (page) => page.locator("#inbox-top button, #pane-top button").locator("visible=true").first();
const back = (page) => page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
const picture = async (page, what) => { if (pictures) await page.screenshot({ path: `${pictures}/inbox-${what}.png` }); };
const places = (page) => page.evaluate(() => [...document.querySelectorAll("main a, main button, textarea, main h1, main h2")]
  .filter((e) => e.checkVisibility() && !e.matches("[phx-click=show]"))
  .map((e) => { const r = e.getBoundingClientRect(); return [e.getAttribute("href") || e.tagName, Math.round(r.x), Math.round(r.y), Math.round(r.height)].join(" "); }));
const stays = (what, before, after) => check(what, before.join("\n") === after.join("\n"),
  before.map((b, n) => (b === after[n] ? "" : `\n  ${b} -> ${after[n]}`)).join(""));
const answer = async (page, id, text) => {
  await page.goto(`${url}`);
  await page.click(`.row[href*="q=${id}%3A"]`);
  await page.fill(field, text);
  await page.click("text='Send'");
  await page.waitForURL("**/inbox?*sent=*");
};
const journal = async (page, id) => (await page.request.get(`http://127.0.0.1:${port}/tasks/${id}`)).text();

(async () => {
  await until("ready");
  const browser = await playwright[name].launch();
  const page = await open(browser);
  const small = await open(browser, phone);
  const other = await open(browser);
  await small.tap(".row >> nth=0");
  await small.waitForURL("**/inbox?q=t-1*");
  await connected(small);
  check("the question that waits longest is on the page", (await task(page)) === "t-1");

  // Typing, while a new question comes.
  await page.locator(field).pressSequentially("Yes, but ");
  await small.fill(field, "From the phone");
  let was = await places(page);
  const wasSmall = await places(small);
  await tell("end t-3");
  await news(page).filter({ hasText: "Show 1 new question" }).waitFor();
  await news(small).filter({ hasText: "Show 1 new question" }).waitFor();
  stays("a new question moves nothing", was, await places(page));
  stays("also on a phone", wasSmall, await places(small));
  await page.keyboard.type("keep the old one.");
  check("the cursor is still in the field", (await typed(page)) === "Yes, but keep the old one.");
  check("it fits a phone", (await small.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
  await picture(page, "new-question");
  await picture(small, "new-question-phone");
  await news(page).click();
  await page.waitForSelector(".row[href*='t-3']");
  check("shown, it leaves the question and the words", (await task(page)) === "t-1" && (await typed(page)) === "Yes, but keep the old one.");

  // Without a connection.
  await page.context().setOffline(true);
  await small.context().setOffline(true);
  await page.evaluate(() => 1);
  await tell("kill", "killed");
  await page.waitForSelector(".offline", { state: "visible" });
  await page.locator(field).focus();
  await page.keyboard.press("End");
  await page.keyboard.type(" Please.");
  await page.context().setOffline(false);
  await small.context().setOffline(false);
  await tell("start", "ready");
  await page.waitForSelector(".offline", { state: "hidden", timeout: 60000 });
  await small.waitForSelector(".offline", { state: "hidden", timeout: 60000 });
  await page.waitForTimeout(1000);
  check("after a restart the words are there, for the same question", (await typed(page)) === "Yes, but keep the old one. Please." && (await task(page)) === "t-1", `${await typed(page)} for ${await task(page)}`);
  check("also on the phone", (await typed(small)) === "From the phone" && (await task(small)) === "t-1");

  // An answer that doesn't arrive.
  await page.route("**/inbox", (r) => (r.request().method() === "POST" ? r.abort() : r.continue()));
  await page.click("text='Send'").catch(() => {});
  await page.waitForTimeout(500);
  await page.unroute("**/inbox");
  await page.goto(url);
  await connected(page);
  await page.waitForTimeout(300);
  check("an answer that didn't arrive is still there", (await typed(page)).endsWith("Please."));

  // Another device answers.
  const settled = (p) => p.locator("#pane-text h2", { hasText: "No longer needs you" });
  const kept = (p) => p.inputValue(".kept textarea");
  await answer(other, "t-1", "The other device");
  await settled(page).waitFor();
  await settled(small).waitFor();
  check("a question that is answered elsewhere has no form any more", (await page.locator("#pane-text form").count()) === 0);
  check("it says who answered it", (await page.innerText("#pane-text")).includes("was answered on another page: The other device"), await page.innerText("#pane-text"));
  check("the title doesn't count it", (await page.title()) === "Inbox (2) - Willow", await page.title());
  // Longer than the script waits before it goes on.
  await page.waitForTimeout(2500);
  check("and its words stay", (await settled(page).isVisible()) && (await kept(page)).endsWith("Please."));
  await picture(page, "answered-elsewhere");
  await picture(small, "answered-elsewhere-phone");
  await back(page);
  await page.waitForSelector(".row[href*='t-1%3A']", { state: "detached" });
  check("also when one comes back to the tab", (await settled(page).isVisible()) && (await kept(page)).endsWith("Please."));
  check("the other device has its words too", (await kept(small)) === "From the phone");
  await small.tap("text='Show the next one'");
  await small.waitForSelector(field);
  check("they are not in the field for another question", (await typed(small)) === "" && (await kept(small)) === "From the phone");
  await page.click("text='Show the next one'");
  await page.waitForFunction(() => !document.querySelector("[name=key]")?.value.startsWith("t-1:"));
  check("the next question has an empty field", (await task(page)) === "t-2" && (await typed(page)) === "");
  await picture(page, "next-question");
  check("the words for the one before are above it", (await page.inputValue(".kept textarea")).endsWith("Please."));
  await page.reload();
  await connected(page);
  await page.waitForTimeout(300);
  check("also after loading again", (await page.inputValue(".kept textarea")).endsWith("Please.") && (await typed(page)) === "");
  const log = await journal(page, "t-1");
  check("the task got one answer", log.includes("The other device") && !log.includes("From the phone") && !log.includes("Please."));

  // Nothing is typed for the second one yet: it goes on by itself.
  const idle = await open(browser, {}, `${url}?q=t-2:6:gate`);
  // Answered while this one had no connection.
  await page.fill(field, "For the second");
  await page.goto("about:blank");
  // This time on the task's own page, which a third one has open too.
  const own = `http://127.0.0.1:${port}/tasks/t-2`;
  const third = await open(browser, phone, own);
  await third.locator(field).pressSequentially("Words on the task's page");
  await other.goto(own);
  await connected(other);
  await other.fill(field, "Fine");
  await picture(other, "on-the-task");
  await other.click("text='Send'");
  await other.waitForFunction(() => !document.querySelector("[name=key]"));
  check("an answer on the task's page comes back to it", other.url().startsWith(own), other.url());
  await third.waitForSelector("textarea[name=words]", { state: "detached" });
  check("there too unsent words stay when the question is gone", (await kept(third)) === "Words on the task's page");
  await third.context().close();
  await settled(idle).waitFor();
  await idle.waitForFunction(() => document.querySelector("[name=key]")?.value.startsWith("t-3:"), null, { timeout: 8000 });
  check("without words for it the next question comes by itself", (await idle.innerText("#pane-notices")).includes("was answered"));
  await page.goBack();
  await connected(page);
  await page.locator(".kept textarea").waitFor();
  await page.waitForFunction(() => document.querySelector("[name=key]")?.value.startsWith("t-3:"));
  check("what was typed before a question went is there, and not for the next one", (await page.inputValue(".kept textarea")) === "For the second" && (await typed(page)) === "", `${page.url()}: ${await page.inputValue(".kept textarea")} / ${await typed(page)}`);

  // One that arrives.
  await page.fill(field, "Go on");
  await page.click("text='Send'");
  await page.waitForURL("**/inbox?*sent=*");
  await connected(page);
  check("after the last answer nothing needs a person", await page.locator("h2", { hasText: "Nothing needs you" }).isVisible());
  check("and nothing of it is kept", (await page.evaluate(() => Object.keys(sessionStorage).filter((k) => k.startsWith("draft:answer:t-3")).length)) === 0);
  check("the answer has arrived", (await journal(page, "t-3")).includes("Go on"));

  // What the browsers say of a request that the service, killed above, didn't answer.
  const wrong = errors.filter((e) => !/WebSocket|ERR_CONNECTION_REFUSED|ERR_INTERNET_DISCONNECTED|ERR_FAILED|Could not connect|Connection terminated unexpectedly|can.t establish|status of 409|offline/i.test(e));
  check("no errors in the browser", wrong.length === 0, wrong.join("\n"));
  await browser.close();
})().catch((e) => { failed++; console.log("FAIL", e.message); }).finally(() => {
  service.on("exit", () => process.exit(failed ? 1 : 0));
  service.stdin.end();
});
