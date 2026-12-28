// 100 open pages for 15 seconds. node check/load.js
const { execSync } = require('child_process');
const http = require('http'), crypto = require('crypto');
const N = 100, S = 15; const get = p => fetch('http://127.0.0.1:4173' + p).then(r => r.text());
const pid = execSync("pgrep -f 'beam.smp.*[Nn]apkin' | head -1 || true").toString().trim() || execSync('pgrep beam.smp | tail -1').toString().trim();
const cpu = () => { const f = require('fs').readFileSync(`/proc/${pid}/stat`, 'utf8').split(') ')[1].split(' '); return (+f[11] + +f[12]) * 10 };
let bytes = 0, n = 0;
const open = i => new Promise(done => { const r = http.request({ port: 4173, path: '/live/websocket?vsn=2.0.0', headers: { connection: 'Upgrade', upgrade: 'websocket', origin: 'http://127.0.0.1:4173', 'sec-websocket-version': 13, 'sec-websocket-key': crypto.randomBytes(16).toString('base64') } });
  r.on('upgrade', (x, s) => { const b = Buffer.from(JSON.stringify(['1', '1', 'lv:' + i, 'phx_join', {}])), m = crypto.randomBytes(4);
    s.write(Buffer.concat([Buffer.from([0x81, 0x80 | b.length]), m, b.map((c, j) => c ^ m[j % 4])])); s.on('data', d => { bytes += d.length; n++ }); done(s) }); r.end() });
const wait = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  await get('/memory'); const [m0, p0] = (await get('/memory')).split(' ').map(Number);
  const all = await Promise.all([...Array(N).keys()].map(open)); await wait(3000);
  const c0 = cpu(), b0 = bytes, n0 = n; await wait(S * 1000);
  const c1 = cpu(), b1 = bytes, n1 = n; const [m1, p1] = (await get('/memory')).split(' ').map(Number);
  console.log(`${N} pages, 2 looks a second each: ${((m1 - m0) / N / 1024).toFixed(0)} KB and ${((p1 - p0) / N).toFixed(1)} processes a page, ${((b1 - b0) / (n1 - n0)).toFixed(0)} bytes and ${((c1 - c0) / (n1 - n0)).toFixed(2)} ms CPU an update, ${((c1 - c0) / S / 10).toFixed(0)} % of one core, ${n1 - n0} updates`);
  // Half end politely, half are cut.
  all.forEach((s, i) => i % 2 ? s.destroy() : s.resetAndDestroy()); await wait(1500);
  const [, p2] = (await get('/memory')).split(' ').map(Number); console.log(`processes before ${p0}, open ${p1}, after all closed ${p2}`);
})();
