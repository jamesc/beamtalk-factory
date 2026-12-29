// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Opens a page of a service that runs already, as another device does: through a stand-in for
// `tailscale serve`, which adds the login. The page has to show a new task without a reload.
// scripts/check_server.sh calls it for the server that it has set up. Needs Playwright and openssl.
//
//   node scripts/check_server_page.js <port of the service> <port for other devices> <address> <login>
const { execFileSync } = require("child_process");
const { mkdtempSync, readFileSync, rmSync } = require("fs");
const http = require("http");
const https = require("https");
const { chromium } = require("playwright");
const [, , port, remote, address, login] = process.argv;
const { hostname, port: outside } = new URL(address);
let failed = 0;
const check = (what, good, more = "") => { if (!good) failed++; console.log(`${good ? "ok   " : "WRONG"} ${what} ${good ? "" : more}`); };

function standIn() {
  const folder = mkdtempSync("/tmp/server-page-");
  execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", `/CN=${hostname}`,
    "-keyout", `${folder}/key`, "-out", `${folder}/cert`], { stdio: "ignore" });
  const keys = { key: readFileSync(`${folder}/key`), cert: readFileSync(`${folder}/cert`) };
  rmSync(folder, { recursive: true });
  const pass = (from) => http.request({ host: "127.0.0.1", port: remote, method: from.method, path: from.url,
    headers: { ...from.headers, "tailscale-user-login": login } });
  const server = https.createServer(keys, (from, to) => {
    const on = pass(from);
    on.on("response", (r) => { to.writeHead(r.statusCode, r.headers); r.pipe(to); });
    on.on("error", (e) => { console.log("WRONG", e.message); to.destroy(); });
    from.pipe(on);
  });
  server.on("upgrade", (from, socket) => {
    const on = pass(from);
    const head = (r) => `HTTP/1.1 ${r.statusCode} ${r.statusMessage}\r\n`
      + Object.entries(r.headers).map(([name, value]) => `${name}: ${value}\r\n`).join("") + "\r\n";
    on.on("upgrade", (r, other, first) => {
      socket.write(head(r));
      socket.write(first);
      other.pipe(socket).pipe(other);
      for (const end of [other, socket]) end.on("error", () => { other.destroy(); socket.destroy(); });
    });
    on.on("response", (r) => { socket.end(head(r)); r.resume(); });
    on.on("error", () => socket.destroy());
    on.end();
  });
  return new Promise((done, wrong) => server.on("error", wrong).listen(outside || 443, "127.0.0.1", () => done(server)));
}

(async () => {
  await standIn();
  const browser = await chromium.launch({ args: ["--no-proxy-server", `--host-resolver-rules=MAP ${hostname} 127.0.0.1`] });
  const page = await browser.newPage({ ignoreHTTPSErrors: true });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(address);
  const is = (wait) => wait.then(() => true, () => false);
  check("the page connects", await is(page.waitForSelector("[data-phx-main].phx-connected", { timeout: 15000 })), errors.join("\n"));
  await page.evaluate(() => { window.mark = 1; });
  const text = `Mend the clock ${Date.now()}`;
  const made = await fetch(`http://127.0.0.1:${port}/api/tasks`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ prompt: text }) });
  check("a task is made elsewhere", made.ok, `status ${made.status}`);
  // Nothing moves under a finger, so it is a button that says what is new, unless nothing was there yet.
  const button = page.locator("#home-top button");
  const task = page.getByText(text).first();
  check("the page changes by itself", await is(button.or(task).first().waitFor({ timeout: 15000 })));
  if (await button.isVisible()) await button.click();
  check("it shows the task", await is(task.waitFor({ timeout: 15000 })));
  check("it was never loaded again", (await page.evaluate(() => window.mark)) === 1);
  check("no errors in the browser", errors.length === 0, errors.join("\n"));
  await browser.close();
})().catch((e) => { failed++; console.log("WRONG", e.message); }).finally(() => process.exit(failed ? 1 : 0));
