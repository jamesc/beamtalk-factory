// Copyright 2026 factory authors
// SPDX-License-Identifier: Apache-2.0

// Connects the page to its actor. The path is that of this script, without its name.
(() => {
  const path = new URL(document.currentScript.src).pathname.replace(/\/[^/]*$/, "");
  new LiveView.LiveSocket(path, Phoenix.Socket, {}).connect();
})();
