// Upgrades from elsewhere. node check/origin.js
const http = require('http');
for (const origin of ['http://127.0.0.1:4173', 'http://evil.example', undefined]) {
  const r = http.request({ port: 4173, path: '/live/websocket?vsn=2.0.0', headers: { connection: 'Upgrade', upgrade: 'websocket', 'sec-websocket-version': 13, 'sec-websocket-key': 'dGhlIHNhbXBsZSBub25jZQ==', ...(origin && { origin }) } });
  r.on('response', x => console.log(origin, x.statusCode)); r.on('upgrade', (x, s) => { console.log(origin, x.statusCode); s.destroy() }); r.end();
}
