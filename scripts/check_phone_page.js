// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Adds a phone on the page /phone in a real Chromium, sends it a test and shows that. The service is
// real (scripts/live_phone.py). Two things are stand-ins on this machine: `tailscale serve`, and the
// push service, which looks at the signature and decrypts the message by itself, with other code than
// the service. Nothing goes to a real one. Needs a built project, openssl and Playwright.
//
//   node scripts/check_phone_page.js [directory for pictures]
const { spawn, execFileSync } = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const http = require("http");
const https = require("https");
const os = require("os");
const path = require("path");
const playwright = require("playwright");
const [, , pictures] = process.argv;
const [port, remote, front, push] = [4191, 4192, 4193, 4194];
const host = `willow.example.ts.net:${front}`;
const url = `https://${host}`;
let failed = 0;
const check = (what, good, more = "") => { if (!good) failed++; console.log(`${good ? "ok  " : "FAIL"} ${what} ${good ? "" : more}`); };

// --- The push service ---
const receiver = crypto.createECDH("prime256v1");
const point = receiver.generateKeys();
const auth = crypto.randomBytes(16);
const b64 = (bytes) => Buffer.from(bytes).toString("base64url");
const mac = (key, ...parts) => crypto.createHmac("sha256", key).update(Buffer.concat(parts.map((p) => Buffer.from(p)))).digest();
function open(body) {
  const [salt, length, sender, sealed] = [body.subarray(0, 16), body[20], body.subarray(21, 86), body.subarray(86)];
  if (length !== 65) throw new Error("no key of the sender");
  const input = mac(mac(auth, receiver.computeSecret(sender)), "WebPush: info\0", point, sender, [1]);
  const start = mac(salt, input);
  const cipher = crypto.createDecipheriv("aes-128-gcm", mac(start, "Content-Encoding: aes128gcm\0\x01").subarray(0, 16),
    mac(start, "Content-Encoding: nonce\0\x01").subarray(0, 12));
  cipher.setAuthTag(sealed.subarray(-16));
  const text = Buffer.concat([cipher.update(sealed.subarray(0, -16)), cipher.final()]);
  return text.subarray(0, text.lastIndexOf(2)).toString();
}
function signer(header, wanted) {
  const [, token, key] = header.match(/^vapid t=([^,]+), k=(\S+)$/);
  const [head, claims, signature] = token.split(".");
  const raw = Buffer.from(key, "base64url");
  const jwk = { kty: "EC", crv: "P-256", x: b64(raw.subarray(1, 33)), y: b64(raw.subarray(33)) };
  const good = crypto.verify("sha256", Buffer.from(`${head}.${claims}`),
    { key: crypto.createPublicKey({ key: jwk, format: "jwk" }), dsaEncoding: "ieee-p1363" }, Buffer.from(signature, "base64url"));
  const said = JSON.parse(Buffer.from(claims, "base64url"));
  const hours = (said.exp - Date.now() / 1000) / 3600;
  return good && said.aud === wanted && hours > 0 && hours <= 24 && key;
}
const came = [];
let status = 201;
const pushes = http.createServer((request, response) => {
  const parts = [];
  request.on("data", (d) => parts.push(d));
  request.on("end", () => { came.push({ path: request.url, headers: request.headers, body: Buffer.concat(parts) }); response.writeHead(status).end(); });
}).listen(push, "127.0.0.1");

// --- `tailscale serve` ---
const folder = fs.mkdtempSync(path.join(os.tmpdir(), "phone-page-"));
execFileSync("openssl", ["req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "2",
  "-subj", "/CN=willow.example.ts.net", "-addext", "subjectAltName=DNS:willow.example.ts.net",
  "-keyout", `${folder}/key`, "-out", `${folder}/cert`], { stdio: "ignore" });
const fronts = https.createServer({ key: fs.readFileSync(`${folder}/key`), cert: fs.readFileSync(`${folder}/cert`) }, (request, response) => {
  const headers = { ...request.headers, "tailscale-user-login": "ann@example.com", "x-forwarded-proto": "https" };
  const passed = http.request({ host: "127.0.0.1", port: remote, path: request.url, method: request.method, headers },
    (answer) => { response.writeHead(answer.statusCode, answer.headers); answer.pipe(response); });
  passed.on("error", () => response.destroy());
  request.pipe(passed);
}).listen(front, "127.0.0.1");
fs.rmSync(folder, { recursive: true });

const service = spawn("python3", [`${__dirname}/live_phone.py`, port, remote, url, push], { stdio: ["pipe", "pipe", "inherit"] });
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
const picture = async (page, what) => { if (pictures) await page.screenshot({ path: `${pictures}/phone-${what}.png`, fullPage: true }); };

// Chromium would ask Google for an address, so the page gets one that is made up.
const address = "https://fcm.googleapis.com/fcm/send/stand-in:1";
const standIn = ({ address, p256dh, auth }) => {
  const make = (key) => ({
    endpoint: address, options: { applicationServerKey: key },
    toJSON: () => ({ endpoint: address, expirationTime: null, keys: { p256dh, auth } }),
    unsubscribe: async () => { localStorage.removeItem("told"); return true; },
  });
  PushManager.prototype.getSubscription = async () => {
    const told = localStorage.getItem("told");
    return told ? make(Uint8Array.from(JSON.parse(told)).buffer) : null;
  };
  PushManager.prototype.subscribe = async (options) => {
    if (!options.userVisibleOnly) throw new Error("not allowed");
    localStorage.setItem("told", JSON.stringify([...options.applicationServerKey]));
    return make(options.applicationServerKey.buffer);
  };
};

let shownNow = async () => "";
(async () => {
  await until("ready");
  const browser = await playwright.chromium.launch({
    // The whole browser: the small one that Playwright takes by itself shows no notifications.
    channel: "chromium",
    // No proxy, as everything is on this machine.
    env: Object.fromEntries(Object.entries(process.env).filter(([key]) => !/proxy/i.test(key))),
    args: ["--ignore-certificate-errors", "--host-resolver-rules=MAP willow.example.ts.net 127.0.0.1, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
  });
  const { defaultBrowserType, ...pixel } = playwright.devices["Pixel 7"];
  const context = await browser.newContext({ ...pixel, ignoreHTTPSErrors: true });
  await context.addInitScript(standIn, { address, p256dh: b64(point), auth: b64(auth) });
  const page = await context.newPage();
  page.setDefaultTimeout(10000);
  shownNow = () => page.innerText("main");
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  const button = page.locator("#phone-add");

  await page.goto(`${url}/phone`);
  await button.waitFor();
  await picture(page, "before");
  check("it fits a phone", (await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
  await context.grantPermissions(["notifications"], { origin: url });
  await page.reload();
  await button.click();
  await page.locator("li", { hasText: "Chrome on Android" }).waitFor();
  await page.locator("li", { hasText: "This is the one you are using." }).waitFor();
  check("a tap adds the phone, and the page says that it is this one", true);
  check("the button is gone", !(await button.isVisible()));

  await page.click("text=Send a test to all");
  await page.locator("li", { hasText: "Last message sent" }).waitFor();
  await picture(page, "added");
  const [first] = came;
  check("the push service got one message, at the address of the phone", came.length === 1 && first.path === "/fcm/send/stand-in:1");
  check("it knows who sent it", signer(first.headers.authorization, "https://fcm.googleapis.com") === (await button.getAttribute("data-key")));
  const text = open(first.body);
  check("the phone can read it", JSON.parse(text).notification.title === "Willow can reach this phone", text);

  // The browser shows it, also when no page is open.
  const [worker] = context.serviceWorkers();
  const session = await context.newCDPSession(page);
  const registered = new Promise((done) => session.on("ServiceWorker.workerRegistrationUpdated", (e) => e.registrations.length && done(e.registrations[0].registrationId)));
  await session.send("ServiceWorker.enable");
  const registrationId = await registered;
  const deliver = async (data) => {
    // A browser closes one a little later, and by its tag, so that could be the next one.
    await worker.evaluate(async () => {
      for (let open; (open = await self.registration.getNotifications()).length;) {
        open.forEach((n) => n.close());
        await new Promise((r) => setTimeout(r, 50));
      }
    });
    await page.waitForTimeout(300);
    await session.send("ServiceWorker.deliverPushMessage", { origin: url, registrationId, data });
    // Whoever asks Chromium for the open ones while it is about to show one makes it forget that one.
    await page.waitForTimeout(1000);
    return worker.evaluate(async () => (await self.registration.getNotifications()).map((n) => ({ title: n.title, body: n.body, tag: n.tag })));
  };
  const tap = () => worker.evaluate(async () => {
    // The browser opens a window only for a real tap.
    let opened = "none";
    self.clients.openWindow = async (to) => { opened = String(to); };
    self.clients.matchAll = async () => [];
    const [notification] = await self.registration.getNotifications();
    const event = new NotificationEvent("notificationclick", { notification });
    self.dispatchEvent(event);
    for (let i = 0; i < 100 && opened === "none"; i++) await new Promise((r) => setTimeout(r, 20));
    return opened;
  });
  const shown = await deliver(text);
  check("the browser shows it", shown.length === 1 && shown[0].title === "Willow can reach this phone" && shown[0].body === "This was a test. There is nothing to do." && shown[0].tag === "test", JSON.stringify(shown));
  const opened = await tap();
  check("a tap opens the page", opened.startsWith(`${url}/phone?test=`), opened);
  await page.goto(opened);
  check("which says that the test arrived", /The test arrived\. It was sent (just now|\d+ \S+ ago)/.test(await page.innerText("main")), await page.innerText("main"));
  await picture(page, "arrived");
  await deliver(JSON.stringify({ notification: { title: "x", navigate: "https://example.com/" } }));
  check("but never one of another site", (await tap()) === `${url}/`);
  await deliver(JSON.stringify({ notification: { title: "x", navigate: "javascript:alert(1)" } }));
  check("nor a script", (await tap()) === `${url}/`);
  const odd = await deliver("not JSON");
  check("one that can't be read shows something still", odd.length === 1 && odd[0].title === "Willow needs you", JSON.stringify(odd));

  // Something new waits for a person. After a restart that is no news.
  const titles = () => came.map((c) => JSON.parse(open(c.body)).notification.title);
  const needs = () => titles().filter((t) => t === "Willow needs you").length;
  check("nothing waits, so there was no message", needs() === 0);
  service.stdin.write("break\n");
  for (let i = 0; i < 300 && !needs(); i++) await page.waitForTimeout(100);
  check("something new makes one message", needs() === 1 && came[came.length - 1].headers.topic === "needs-you", titles().join());
  const news = open(came[came.length - 1].body);
  const seen = await deliver(news);
  check("it says only that Willow needs you, and what a tap does", seen.length === 1 && seen[0].title === "Willow needs you" && seen[0].body === "Tap to open your inbox.", JSON.stringify(seen));
  check("a tap opens the inbox", (await tap()) === `${url}/inbox`);
  await page.goto(`${url}/inbox`);
  check("which has it", (await page.innerText("main")).includes("definition can't be used"), await page.innerText("main"));
  service.stdin.write("again\n");
  await until("ready");
  await page.waitForTimeout(8000);
  check("a restart sends nothing twice", needs() === 1, titles().join());
  service.stdin.write("mend\n");
  await page.waitForTimeout(3000);
  await page.goto(`${url}/phone`);
  await page.locator("li", { hasText: "This is the one you are using." }).waitFor();
  check("a restart keeps the phone", true);
  status = 410;
  const before = came.length;
  await page.click("text=Send a test to all");
  await page.waitForSelector("text=No phone gets messages.");
  check("one that is gone is forgotten", came.length === before + 1);
  await button.waitFor();
  status = 201;
  await button.click();
  await page.locator("li button", { hasText: "Remove" }).click();
  await page.waitForSelector("text=No phone gets messages.");
  check("it can be added again, and removed", true);

  const none = await browser.newContext({ ...pixel, ignoreHTTPSErrors: true });
  const without = await none.newPage();
  await without.addInitScript(() => { delete window.PushManager; });
  await without.goto(`${url}/phone`);
  await without.waitForSelector("#phone-said:has-text(\"can't get messages\")");
  check("a browser that can't says so", true);
  const other = await browser.newPage();
  await other.goto(`http://127.0.0.1:${port}/phone`);
  check("on this machine the page says where to go", (await other.innerText("main")).includes(`${url}/phone`) && !(await other.locator("#phone-add").count()));
  check("no page had an error", errors.length === 0, errors.join("\n"));

  await browser.close();
  service.stdin.end();
  await until("clean");
  check("no log has the key or an address", true);
})().catch(async (e) => { failed++; console.error(e, "\nThe page said:\n" + await shownNow().catch(String)); }).finally(() => {
  service.stdin.end();
  pushes.close();
  fronts.close();
  fronts.closeAllConnections();
  setTimeout(() => process.exit(failed ? 1 : 0), 3000);
});
