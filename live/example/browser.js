// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Whether Phoenix's client and this package understand each other, in a real browser. Starts the
// example, so nothing else may listen on port 4173. Needs Playwright.
//
//   node browser.js [chromium|firefox|webkit]
const { spawn } = require("child_process");
const playwright = require("playwright");
const url = "http://127.0.0.1:4173/";
let failed = 0;
const check = (name, good, more = "") => { if (!good) failed++; console.log(`${good ? "ok  " : "FAIL"} ${name} ${more}`); };
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

let server;
async function start() {
  server = spawn("beamtalk", ["run", "Example", "main:"], { cwd: __dirname, detached: true, stdio: "ignore" });
  for (let i = 0; i < 300; i++) { try { await fetch(url); return; } catch { await pause(100); } }
  throw new Error("the example doesn't start");
}
const stop = () => { try { process.kill(-server.pid, "SIGKILL"); } catch {} };

(async () => {
  await start();
  const browser = await playwright[process.argv[2] || "chromium"].launch();
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) errors.push(m.text()); });
  await page.goto(url);
  const connected = () => page.waitForSelector(".phx-connected", { timeout: 30000 });
  const count = async () => +(await page.textContent("#count"));
  await connected();
  let before = await count();
  await pause(700);
  check("it changes by itself", (await count()) > before);

  await page.click("summary");
  await page.click("#text");
  await page.evaluate(() => { window.field = document.querySelector("#text"); window.lost = 0; field.addEventListener("blur", () => lost++); });
  const words = "typed while the part with the field changes";
  await page.keyboard.type(words, { delay: 40 });
  await page.keyboard.press("Home");
  await page.keyboard.type("X");
  await pause(600);
  const state = await page.evaluate(() => ({ text: field.value, focus: document.activeElement === field, lost, at: field.selectionStart }));
  check("text, focus and cursor stay", state.text === "X" + words && state.focus && !state.lost && state.at === 1, JSON.stringify(state));
  check("what is open stays open", await page.evaluate(() => document.querySelector("details").open));

  before = await count();
  await page.click("#more");
  await page.waitForFunction((n) => +document.querySelector("#count").textContent >= n + 1000, before);
  check("a click arrives", true);

  await page.click("#crash");
  await page.waitForFunction(() => +document.querySelector("#count").textContent < 1000, null, { timeout: 15000 });
  await pause(500);
  check("after a crash of the page the text is there", (await page.inputValue("#text")) === "X" + words);

  check("no errors in the browser", errors.length === 0, errors.join("\n"));
  stop();
  await page.waitForSelector(".phx-connected", { state: "detached" });
  await page.click("#text");
  await page.keyboard.press("End");
  await page.keyboard.type(" offline");
  await start();
  await connected();
  await pause(500);
  check("after a restart the text is there", (await page.inputValue("#text")) === "X" + words + " offline");

  await page.focus("#text");
  await page.keyboard.press("Enter");
  await page.waitForSelector("#notes li");
  await pause(500);
  check("a form is sent once, and the field is empty", (await page.locator("#notes li").count()) === 1 && (await page.inputValue("#text")) === "");
  await browser.close();
})().catch((e) => check("no exception", false, e.message)).finally(() => { stop(); process.exit(failed ? 1 : 0); });
