// What a changed part does to things that only the browser knows. node check/edges.js [small]
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('http://127.0.0.1:4173/' + (process.argv[2] || '')); await p.waitForSelector('.phx-connected');
  const say = (n, v) => console.log((process.argv[2] || 'phoenix').padEnd(8), n, v);
  await p.click('#text'); await p.keyboard.type('hello'); await p.keyboard.press('Enter');
  await p.waitForSelector('#told li'); await p.waitForTimeout(800);
  say('field after Enter (should be empty):', JSON.stringify(await p.inputValue('#text')));
  // A connection that takes 400 ms, and typing that goes on.
  const cdp = await p.context().newCDPSession(p); await cdp.send('Network.enable');
  await p.waitForFunction(() => document.querySelector('details'), null, { timeout: 9000 });
  await p.click('summary'); say('details opened:', await p.evaluate(() => document.querySelector('details').open));
  const strip = await p.textContent('.strip'); await p.waitForFunction(s => document.querySelector('.strip').textContent !== s, strip, { timeout: 9000 });
  say('details after its part changed (should be true):', await p.evaluate(() => document.querySelector('details')?.open));
  await p.evaluate(() => { const r = document.createRange(); r.selectNodeContents(document.querySelector('#told li')); getSelection().removeAllRanges(); getSelection().addRange(r) });
  await p.waitForTimeout(1200); say('selected text after updates (should be hello):', JSON.stringify(await p.evaluate(() => getSelection().toString())));
  await b.close();
})().catch(e => { console.log('FAIL', e.message); process.exit(1) });
