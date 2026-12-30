// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// For a page that loads itself again: only once the server answers, so that the browser never shows
// its own error page instead. That one has no script and would stay.
(() => {
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));

  // Also that there is no such page, or the way to a login. A proxy says with 502 or 503 that the
  // server is not there.
  const answers = async (address) => {
    const stop = new AbortController();
    const timer = setTimeout(() => stop.abort(), 10000);
    try {
      return (await fetch(address, { cache: "no-store", redirect: "manual", signal: stop.signal })).status < 500;
    } catch {
      return false;
    } finally {
      clearTimeout(timer);
      stop.abort();
    }
  };
  const answered = async (address, missed = () => {}) => {
    while (!(await answers(address))) {
      missed();
      await wait(2000);
    }
  };

  // Phoenix's client loads the page again some seconds after the server closed the connection, and
  // when the server no longer knows the page. `live` is its LiveSocket.
  const guard = (live) => {
    const { reloadWithJitter, redirect } = live;
    // Of several that come while the server doesn't answer, the last one counts.
    let next = null;
    const after = async (address, go) => {
      const isWaiting = next !== null;
      next = { address, go };
      if (isWaiting) return;
      let last;
      do {
        last = next;
        await answered(last.address);
      } while (last !== next);
      next = null;
      last.go();
    };
    live.reloadWithJitter = (...all) => {
      live.disconnect();
      after(location.href, () => reloadWithJitter.apply(live, all));
    };
    live.redirect = (to, ...more) => after(to, () => redirect.call(live, to, ...more));
  };

  // A page without a connection has its address in `data-to` of this script, and after that the
  // milliseconds in `data-after`. The element with the id "not-connected" says why nothing changes.
  const { to, after } = document.currentScript.dataset;
  if (to) {
    setTimeout(async () => {
      await answered(to, () => { document.getElementById("not-connected").hidden = false; });
      if (new URL(to, location.href).href === location.href) location.reload(); else location.replace(to);
    }, Number(after));
  }

  window.Again = { guard };
})();
