// The page in a real browser. node check/page.js
const { chromium } = require('playwright');
const fs = require('fs');
const url = 'http://127.0.0.1:4173/', small = process.argv.includes('small');
const ok = (name, good, more = '') => console.log(`${good ? 'ok  ' : 'FAIL'} ${name} ${more}`);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  const errors = []; p.on('pageerror', e => errors.push(e.message)); p.on('console', m => { if (m.type() != 'log') errors.push(m.text()) });
  const frames = []; p.on('websocket', ws => { ws.on('framereceived', f => frames.push(['in', f.payload, Date.now()])); ws.on('framesent', f => frames.push(['out', f.payload, Date.now()])) });
  await p.goto(url + (small ? 'small' : ''));
  ok('the page is there before the connection', (await p.content()).includes('Right now'));
  await p.waitForSelector('.phx-connected');
  const looks = async () => +(await p.textContent('#looks'));
  const a = await looks(); await p.waitForTimeout(1300); ok('it changes by itself', await looks() > a, `${a} -> ${await looks()}`);

  // Typing while the part with the field is changed again and again.
  await p.click('#text');
  await p.evaluate(() => { window.field = document.querySelector('#text'); window.lost = 0; field.addEventListener('blur', () => lost++) });
  const before = await looks();
  const words = 'the quick brown fox jumps over the lazy dog and types on';
  await p.keyboard.type(words, { delay: 60 });
  await p.keyboard.press('Home'); await p.keyboard.type('X');
  await p.waitForTimeout(700);
  const s = await p.evaluate(() => ({ value: field.value, focus: document.activeElement === field, same: field.isConnected, lost, at: field.selectionStart }));
  ok('typing survives', s.value === 'X' + words && s.focus && s.same && !s.lost && s.at === 1, `${await looks() - before} updates; ${JSON.stringify(s)}`);
  await p.evaluate(() => field.blur()); await p.waitForTimeout(1200);
  ok('text stays without focus', await p.inputValue('#text') === 'X' + words);

  // A click.
  const n = frames.length, t = [];
  for (let i = 0; i < 20; i++) {
    const from = await p.textContent('#stop');
    t.push(await p.evaluate(from => new Promise(r => { const t0 = performance.now(); const el = document.querySelector('#stop');
      new MutationObserver((_, o) => { if (document.querySelector('#stop').textContent !== from) { o.disconnect(); r(performance.now() - t0) } }).observe(document.body, { subtree: true, childList: true, characterData: true }); el.click() }), from));
  }
  t.sort((x, y) => x - y); ok('20 clicks', true, `median ${t[10].toFixed(1)} ms, slowest ${t[19].toFixed(1)} ms`);
  const cl = frames.slice(n).find(f => f[0] == 'out' && f[1].includes('"stop"')); console.log('     click:', cl[1]);
  console.log('     answer:', frames.slice(n).find(f => f[0] == 'in' && (small || f[1].includes('phx_reply')) && f[1].includes('button'))[1]);

  // Something that isn't declared.
  await p.evaluate(() => { const el = document.querySelector('#stop'); el.setAttribute('phx-click', 'kill'); el.click() });
  await p.waitForTimeout(700); ok('an undeclared message does nothing', await p.locator('.phx-connected').count() === 1);

  // Reload of the class.
  const src = 'src/stage_page.bt', old = fs.readFileSync(src, 'utf8'); const l0 = await looks();
  try {
    for (const v of [2, 3, 4]) {
      fs.writeFileSync(src, old.replace('version 1<', `version ${v}<`).replace('"Plan"', `"Plan ${v}"`));
      const r0 = Date.now(); await (await fetch(url + 'reload')).text();
      await p.waitForFunction(v => document.querySelector('#version').textContent == `version ${v}`, v, { timeout: 5000 });
      console.log(`     version ${v} seen after ${Date.now() - r0} ms`);
    }
    ok('3 reloads with the page open', await looks() > l0 && await p.inputValue('#text') === 'X' + words, `looks ${l0} -> ${await looks()}, the text is there`);
  } finally { fs.writeFileSync(src, old); await (await fetch(url + 'reload')).text() }

  // The page's actor crashes.
  await p.click('#text'); await p.keyboard.press('End'); await p.keyboard.type('!'); 
  const c0 = Date.now();
  await p.evaluate(() => { const el = document.querySelector('#stop'); el.setAttribute('phx-click', 'crash'); el.click() });
  await p.waitForFunction(() => +document.querySelector('#looks').textContent < 3, null, { timeout: 15000 });
  await p.waitForTimeout(1500);
  ok('after a crash a new actor, with the text', await p.inputValue('#text') === 'X' + words + '!', `after ${Date.now() - c0 - 1500} ms; focus ${await p.evaluate(() => document.activeElement.id)}`);

  const diffs = frames.filter(f => f[0] == 'in' && (small || f[1].includes('"diff"'))).map(f => Buffer.byteLength(f[1])).sort((x, y) => x - y);
  console.log('     join bytes', Buffer.byteLength(frames.find(f => f[0] == 'in' && f[1].includes('"s"'))[1]), 'diffs', diffs.length, 'median', diffs[diffs.length >> 1], 'largest', diffs.at(-1));
  console.log('     smallest diff', frames.filter(f => f[0] == 'in').sort((x, y) => x[1].length - y[1].length)[0][1]);
  console.log('errors', errors);
  if (process.argv.includes('stay')) { // a restart of the service
    fs.writeFileSync(`/tmp/napkin-ready-${small}`, ''); const d0 = Date.now();
    await p.waitForSelector('.phx-connected', { state: 'detached', timeout: 20000 });
    const down = Date.now(); console.log('     connection lost');
    await p.click('#text'); await p.keyboard.press('End'); await p.keyboard.type(' offline');
    await p.waitForSelector('.phx-connected', { timeout: 40000 }); 
    await p.waitForTimeout(1200);
    ok('after a restart', (await p.inputValue('#text')).endsWith('! offline'), `connected again ${Date.now() - down - 1200} ms after the loss; text: ${await p.inputValue('#text')}`);
  }
  await b.close();
})().catch(e => { console.log('FAIL', e.message); process.exit(1) });
