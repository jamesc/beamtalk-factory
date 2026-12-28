// THROWAWAY: a client of our own, on idiomorph. The same attributes as Phoenix's.
(() => {
  const main = document.querySelector('main');
  let ws, tree = {}, ref = 0, tries = 0, opened = 0;
  const send = (name, values) => ws.readyState === 1 && ws.send(JSON.stringify([++ref, name, values]));
  const values = form => Object.fromEntries(new FormData(form));
  const render = () => {
    let html = tree.s[0];
    for (let i = 1; i < tree.s.length; i++) html += tree[i - 1] + tree.s[i];
    Idiomorph.morph(main, html, { morphStyle: 'innerHTML', ignoreActiveValue: true });
  };
  const connect = () => {
    ws = new WebSocket(`ws://${location.host}/small/websocket`);
    ws.onmessage = e => {
      const [, diff] = JSON.parse(e.data);
      if (!Object.keys(diff).length) return;
      const first = !main.classList.contains('phx-connected');
      const kept = first && opened++ ? [...main.querySelectorAll('form[phx-change]')].map(f => [f.getAttribute('phx-change'), values(f)]) : [];
      tree = diff.s ? diff : Object.assign(tree, diff);
      render();
      if (first) { tries = 0; main.classList.add('phx-connected'); kept.forEach(k => send(...k)) }
    };
    ws.onclose = () => { main.classList.remove('phx-connected'); setTimeout(connect, Math.min(5000, 100 * 2 ** tries++)) };
  };
  main.addEventListener('click', e => { const el = e.target.closest('[phx-click]'); if (el) send(el.getAttribute('phx-click'), {}) });
  let timer;
  main.addEventListener('input', e => { const f = e.target.form; if (!f) return; clearTimeout(timer); timer = setTimeout(() => send(f.getAttribute('phx-change'), values(f)), 100) });
  main.addEventListener('submit', e => { e.preventDefault(); clearTimeout(timer); send(e.target.getAttribute('phx-submit'), values(e.target)) });
  connect();
})();
