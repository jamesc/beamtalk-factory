// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Connects the page to its actor. The path is that of this script, without its name. Whether a
// <details> is open and how large a log is are the reader's decision, so an update leaves them.
(() => {
  const path = new URL(document.currentScript.src).pathname.replace(/\/[^/]*$/, "");
  const dom = {
    onBeforeElUpdated(from, to) {
      if (from.tagName === "DETAILS") to.open = from.open;
      if (from.getAttribute("phx-hook") === "Log") to.className = from.className;
    },
  };

  // A list that scrolls. It shows the newest entry until one scrolls up. From then on what one
  // reads stays where it is, whatever comes or goes: each entry has an id.
  const Log = {
    mounted() {
      const list = this.el.querySelector("ol");
      const newest = this.el.querySelector(".newest");
      this.toEnd = () => { list.scrollTop = list.scrollHeight; };
      // The style shows above the log what is under way while its last line can't be seen.
      this.follow = (on) => { this.follows = on; newest.hidden = on; this.el.classList.toggle("away", !on); };
      const isAtEnd = () => list.scrollHeight - list.scrollTop - list.clientHeight < 8;
      list.addEventListener("scroll", () => this.follow(isAtEnd()));
      // What one unfolds makes the list longer, and is to be read.
      list.addEventListener("toggle", () => this.follow(isAtEnd()), true);
      newest.addEventListener("click", () => { this.follow(true); this.toEnd(); list.focus({ preventScroll: true }); });
      // The button is above the log and drawn anew each second. The style has its words.
      this.resize = (event) => {
        if (!event.target.closest("#log-size")) return;
        this.el.classList.toggle("large");
        if (this.follows) this.toEnd();
      };
      document.addEventListener("click", this.resize);
      this.follow(true);
      this.toEnd();
    },
    destroyed() { document.removeEventListener("click", this.resize); },
    beforeUpdate() {
      const list = this.el.querySelector("ol");
      const top = list.getBoundingClientRect().top;
      this.read = this.follows ? [] : [...list.children]
        .map((e) => [e.id, e.getBoundingClientRect()])
        .filter(([, at]) => at.bottom > top)
        .map(([id, at]) => [id, at.top - top]);
    },
    updated() {
      if (this.follows) return this.toEnd();
      const list = this.el.querySelector("ol");
      const top = list.getBoundingClientRect().top;
      // If the oldest are gone, the first one that is still there.
      const [id, at] = this.read.find(([id]) => document.getElementById(id)) || [];
      if (id) list.scrollTop += document.getElementById(id).getBoundingClientRect().top - top - at;
    },
  };

  // A form whose words the browser keeps, in this tab only, until the server has them. The server
  // says so with a cookie, on the way to the next page. Without it, as after a lost connection, they
  // are there again.
  const words = {
    read: (name) => JSON.parse(sessionStorage.getItem(name) || "null"),
    write: (name, value) => (value ? sessionStorage.setItem(name, JSON.stringify(value)) : sessionStorage.removeItem(name)),
  };
  // What was typed for the question `key`, or "".
  const wordsFor = (key) => {
    const name = Object.keys(sessionStorage).find((n) => n.startsWith(`draft:answer:${key}:`));
    return (name && Object.values(words.read(name)?.fields || {}).join("\n").trim()) || "";
  };
  const sending = sessionStorage.getItem("sending");
  if (sending && /(^|; )sent=1/.test(document.cookie)) words.write(sending, null);
  sessionStorage.removeItem("sending");
  document.cookie = "sent=; Max-Age=0; Path=/; SameSite=Strict";

  // Whether the page still has a question that was settled elsewhere, with words for it.
  const hasSettledWords = () => {
    const at = document.getElementById("at");
    return Boolean(at?.dataset.settled && wordsFor(at.dataset.at));
  };

  // Tells the page "show" when a person looks at it anew: when the tab comes back to the front, and
  // when nobody has touched the page for a minute, unless a field has the cursor. `typing` says that
  // there are words that nobody has sent.
  const Look = {
    mounted() {
      let last = Date.now();
      const show = () => {
        last = Date.now();
        const typing = [...document.querySelectorAll("[phx-hook=Draft]")].some((e) => e.hasWords) || hasSettledWords();
        this.pushEvent("show", { typing: typing ? "yes" : "" });
      };
      this.touched = () => { last = Date.now(); };
      this.seen = () => { if (document.visibilityState === "visible") show(); };
      this.kinds = ["pointermove", "pointerdown", "wheel", "scroll", "keydown", "touchmove"];
      for (const kind of this.kinds) addEventListener(kind, this.touched, { capture: true, passive: true });
      document.addEventListener("visibilitychange", this.seen);
      this.timer = setInterval(() => {
        if (Date.now() - last >= 60000 && !document.activeElement?.closest("input, textarea, select")) show();
      }, 1000);
    },
    destroyed() {
      clearInterval(this.timer);
      for (const kind of this.kinds) removeEventListener(kind, this.touched, { capture: true });
      document.removeEventListener("visibilitychange", this.seen);
    },
  };

  // Around a form, or the form itself: keeps the words in it under the name in `data-draft`, or its
  // id. A form that the page hides is shown while it has words that weren't sent.
  const Draft = {
    mounted() {
      const name = `draft:${this.el.dataset.draft || this.el.id}`;
      const fields = [...this.el.querySelectorAll("textarea[name], input[name]:not([type=hidden])")];
      const keep = (isSent) => {
        this.el.hasWords = !isSent && fields.some((f) => f.value !== f.defaultValue);
        const isChanged = fields.some((f) => f.value !== f.defaultValue);
        words.write(name, isChanged ? { fields: Object.fromEntries(fields.map((f) => [f.name, f.value])), isSent } : null);
      };
      const draft = words.read(name);
      if (this.el.hidden && draft?.isSent) words.write(name, null);
      else if (draft?.fields) {
        for (const f of fields) if (f.name in draft.fields) f.value = draft.fields[f.name];
        this.el.hasWords = true;
        // Else nobody would see them.
        for (const f of fields) if (f.value !== f.defaultValue) f.closest("details")?.setAttribute("open", "");
      }
      this.el.addEventListener("input", () => keep(false));
      this.el.addEventListener("submit", () => { keep(true); sessionStorage.setItem("sending", name); });
      this.updated = () => { if (this.el.hasWords) this.el.hidden = false; };
      this.updated();
    },
  };

  // Shows the words that were typed for a question that is gone. Its id has the key of that.
  const Kept = {
    mounted() {
      const text = wordsFor(this.el.id.replace(/^kept:/, ""));
      if (!text) return;
      this.el.querySelector("textarea").value = text;
      this.el.hidden = false;
    },
  };

  // Keeps in the address which question is on the page, so that the same one is there after a lost
  // connection or a restart of the server, whatever is new by then. The title says how many wait.
  // From a question that was settled elsewhere it goes on to the next one, once the page has said
  // so for a moment and the pointer rests, and not while there are words for it. Right after
  // another question has come a click on it does nothing, as it was meant for what was there.
  const At = {
    mounted() {
      this.moved = this.came = 0;
      this.move = () => { this.moved = Date.now(); };
      this.guard = (event) => {
        if (Date.now() - this.came > 700 || !event.target.closest("#pane-text")) return;
        event.preventDefault();
        event.stopImmediatePropagation();
      };
      for (const kind of ["pointermove", "pointerdown", "keydown"]) addEventListener(kind, this.move, { capture: true, passive: true });
      addEventListener("click", this.guard, true);
      this.shown = this.el.dataset.at;
      this.updated();
    },
    destroyed() {
      clearInterval(this.timer);
      for (const kind of ["pointermove", "pointerdown", "keydown"]) removeEventListener(kind, this.move, { capture: true });
      removeEventListener("click", this.guard, true);
    },
    goOn() {
      const since = Date.now();
      clearInterval(this.timer);
      this.timer = setInterval(() => {
        if (Date.now() - Math.max(since, this.moved) < 1500 || hasSettledWords()) return;
        clearInterval(this.timer);
        this.timer = null;
        this.pushEvent("show", { typing: "" });
      }, 250);
    },
    updated() {
      const { at, gone, settled, title } = this.el.dataset;
      if (title) document.title = title;
      if (at !== this.shown) this.came = Date.now();
      this.shown = at;
      if (!settled) { clearInterval(this.timer); this.timer = null; } else if (!this.timer) this.goOn();
      const url = new URL(location.href);
      const set = (name, value) => (value ? url.searchParams.set(name, value) : url.searchParams.delete(name));
      const isChosen = url.searchParams.has("q");
      set("q", isChosen ? at : "");
      set("at", isChosen ? "" : at);
      set("gone", gone);
      if (url.href === location.href) return;
      history.replaceState(history.state, "", url.href);
      live.main?.setHref(url.href);
    },
  };

  // `again-1.js` makes sure that the server is there before the page is loaded again, so that need
  // not take long then.
  const live = new LiveView.LiveSocket(path, Phoenix.Socket, {
    dom, hooks: { Log, Look, Draft, Kept, At }, reloadJitterMin: 500, reloadJitterMax: 2000,
  });
  Again.guard(live);
  live.connect();
})();
