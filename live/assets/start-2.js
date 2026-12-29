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
      const size = this.el.querySelector(".size");
      this.toEnd = () => { list.scrollTop = list.scrollHeight; };
      this.follow = (on) => { this.follows = on; newest.hidden = on; };
      const isAtEnd = () => list.scrollHeight - list.scrollTop - list.clientHeight < 8;
      list.addEventListener("scroll", () => this.follow(isAtEnd()));
      // What one unfolds makes the list longer, and is to be read.
      list.addEventListener("toggle", () => this.follow(isAtEnd()), true);
      newest.addEventListener("click", () => { this.follow(true); this.toEnd(); list.focus({ preventScroll: true }); });
      size.addEventListener("click", () => {
        const large = this.el.classList.toggle("large");
        size.textContent = large ? "Smaller" : "Larger";
        if (this.follows) this.toEnd();
      });
      this.follow(true);
      this.toEnd();
    },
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

  new LiveView.LiveSocket(path, Phoenix.Socket, { dom, hooks: { Log } }).connect();
})();
