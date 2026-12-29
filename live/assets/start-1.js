// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Connects the page to its actor. The path is that of this script, without its name. Whether a
// <details> is open is the reader's decision, so an update leaves it as it is.
(() => {
  const path = new URL(document.currentScript.src).pathname.replace(/\/[^/]*$/, "");
  const dom = { onBeforeElUpdated(from, to) { if (from.tagName === "DETAILS") to.open = from.open; } };
  new LiveView.LiveSocket(path, Phoenix.Socket, { dom }).connect();
})();
