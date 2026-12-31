#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Checks that an agent gets the MCP servers of its worker, and that its task is held without.

usage: scripts/check_mcp_servers.py [claude] [codex]

Without an argument it checks those that are on the PATH. Needs the real CLI, and no
account: as `check_permissions.py` it runs a copy of the built project, with a stand-in for
the model on 127.0.0.1. The worker has a server there, which wants a key, and one that is a
program, which gets a key in its environment. First the server refuses the key. Then it takes
it, and the held task is retried. The agent also asks the server that every agent gets, `willow`, for an issue of
another team, which Willow refuses without asking Linear. Run it again after an update of the CLI: each has its own
form for a server, and says nothing of a field that it doesn't know.
"""

import glob
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from check_permissions import Model, Responses, Service, read, write

KEY = "planted-key-0123456789"
OWN_KEY = "planted-key-of-the-service"
PROGRAM = """import json, os, sys
for line in sys.stdin:
    asked = json.loads(line)
    answers = {
        "initialize": lambda: {"protocolVersion": asked["params"]["protocolVersion"],
                               "capabilities": {"tools": {}}, "serverInfo": {"name": "x", "version": "1"}},
        "tools/list": lambda: {"tools": [{"name": "look", "description": "d", "inputSchema": {"type": "object"}}]},
        "tools/call": lambda: {"content": [{"type": "text", "text": "key " + str(len(os.environ["KEY"]))}]},
    }
    if "id" in asked:
        result = answers.get(asked["method"], dict)()
        print(json.dumps({"jsonrpc": "2.0", "id": asked["id"], "result": result}), flush=True)
"""


def serving(model):
    """The stand-in `model`, which is also the MCP server at /mcp."""

    class Both(model):
        def do_POST(self):
            if self.path != "/mcp":
                self.server.asked += "messages" in self.path or "responses" in self.path
                return super().do_POST()
            asked = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
            self.server.keys.add(self.headers.get("authorization"))
            if self.server.refuses:
                self.send_response(401)
                self.send_header("content-length", "0")
                return self.end_headers()
            if "id" not in asked:
                self.send_response(202)
                self.send_header("content-length", "0")
                return self.end_headers()
            result = {
                "initialize": lambda: {"protocolVersion": asked["params"]["protocolVersion"],
                                       "capabilities": {"tools": {}}, "serverInfo": {"name": "x", "version": "1"}},
                "tools/list": lambda: {"tools": [
                    {"name": "look", "description": "d", "inputSchema": {"type": "object"}}]},
                "tools/call": lambda: {"content": [{"type": "text", "text": "the web answers"}]},
            }.get(asked["method"], dict)()
            self.send("application/json", json.dumps({"jsonrpc": "2.0", "id": asked["id"], "result": result}).encode())

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Both)
    server.results, server.system, server.skill, server.plugin_skill = [], "", False, False
    server.agent_calls, server.agent_results = [], []
    server.keys, server.asked, server.refuses = set(), 0, True
    return server


def wait(service, done, what):
    end = time.time() + 120
    while time.time() < end:
        if done():
            return
        time.sleep(0.2)
    sys.exit(f"{what}:\n" + service.main("status"))


def check(name):
    codex = name == "codex"
    # Not in /tmp, which a sandbox may leave writable.
    base = os.path.realpath(tempfile.mkdtemp(prefix="factory-mcp-", dir=os.path.expanduser("~")))
    server = serving(Responses if codex else Model)
    server.calls = ([("look", {}, "mcp__web"), ("look", {}, "mcp__program"),
                     ("issue", {"number": "OTHER-1"}, "mcp__willow")] if codex
                    else [("mcp__web__look", {}), ("mcp__program__look", {}),
                          ("mcp__willow__issue", {"number": "OTHER-1"})])
    threading.Thread(target=server.serve_forever, daemon=True).start()
    service = Service(base, "edit", server.server_port, "codex" if codex else "claude-code")
    server.data = service.data
    service.env.update(MCP_KEY=KEY, LINEAR_READER=OWN_KEY)
    tree = base + "/tree"
    write(tree + "/factory.yaml", 'schemaVersion: "0.2.0"\nname: f\nrepositories: []\nworkerDefaults:\n  model: m\n')
    write(base + "/program.py", PROGRAM)
    write(tree + "/workers/foreman/worker.md", f"""---
workerRole: foreman
harness:
  type: {"codex" if codex else "claude-code"}
secrets: [{"MCP_KEY" if codex else "MCP_KEY, ANTHROPIC_BASE_URL, ANTHROPIC_API_KEY"}]
mcpServers:
  web:
    url: http://127.0.0.1:{server.server_port}/mcp
    headers:
      Authorization: Bearer ${{MCP_KEY}}
  program:
    command: python3
    args: [{base}/program.py]
    env:
      KEY: ${{MCP_KEY}}
---
Work.
""")
    permissions = service.env["FACTORY_PERMISSIONS"]
    write(permissions, "default:\n  level: edit\n  tools: [mcp__web__look, mcp__program__look]\n"
          "issues:\n  linear:\n    token: LINEAR_READER\n    team: ENG\n", 0o600)
    if codex:
        write(base + "/home/.codex/auth.json", '{"OPENAI_API_KEY":"sk-none"}')
        write(base + "/data/workspaces/.codex/foreman/config.toml",
              f'model_provider = "x"\n[model_providers.x]\nname = "x"\nwire_api = "responses"\n'
              f'base_url = "http://127.0.0.1:{server.server_port}/v1"\nsupports_websockets = false\n')
    found = []
    try:
        started = subprocess.run(["beamtalk", "run", "."], cwd=service.copy, env=service.env,
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True)
        if started.returncode:
            sys.exit(f"the service did not start:\n{started.stdout}{started.stderr}")
        service.main("start", "go")
        wait(service, lambda: "needs you" in service.main("status") or service.events()[-1]["kind"].startswith("TaskC"),
             "the task was not held")
        status = service.main("status")
        if "MCP servers" not in status or "web " not in status:
            found.append(f"`status` does not say which server is not there:\n{status}")
        if server.results:
            found.append("the agent went on without its server")
        early = server.asked
        # Claude Code sends its first one together with the list of its servers.
        if early > (0 if codex else 1):
            found.append(f"the model was asked {early} times before the task was held")
        if server.keys != {f"Bearer {KEY}"}:
            found.append(f"the server got {server.keys or 'nothing'}")
        server.refuses = False
        service.main("retry", service.events()[0]["task"])
        wait(service, lambda: service.events()[-1]["kind"] in ("TaskCompleted", "TaskFailed"), "the task did not end")
        events = service.events()
        if events[-1]["kind"] != "TaskCompleted":
            found.append(f"the task ended with {events[-1]['data']}")
        said = [e["data"]["serversMissing"] for e in events if "serversMissing" in e["data"]]
        if len(said) != 1 or "web " not in said[0]:
            found.append(f"the journal has {said}")
        results = [json.dumps(result) for result in server.results]
        if len(results) != 3 or "the web answers" not in results[0] or f"key {len(KEY)}" not in results[1]:
            found.append(f"the tools answered {results}")
        elif "ENG" not in results[2] or "No such tool" in results[2]:
            found.append(f"Willow's own tool answered {results[2]}")
        shown = status + service.main("status") + json.dumps(events) + "".join(
            read(path) for path in glob.glob(service.data + "/**/*.log", recursive=True))
        if KEY in shown or OWN_KEY in shown:
            found.append("the key is in the status, the journal or a log")
        # Without its address in the agent's environment the CLI would use a real login.
        if not server.asked:
            found.append("the stand-in for the model was never asked")
        print(f"{name}: held after {early} requests to the model, completed after {server.asked}")
        print(f"  {said[0] if said else ''}")
    finally:
        service.remove()
        server.shutdown()
    return [f"{name}: {line}" for line in found]


def main():
    names = sys.argv[1:] or [name for name in ("claude", "codex") if shutil.which(name)]
    if not names or not set(names) <= {"claude", "codex"} or not all(map(shutil.which, names)):
        sys.exit("needs the CLI `claude` or `codex` on the PATH")
    problems = []
    for name in names:
        print(subprocess.run([name, "--version"], capture_output=True, text=True).stdout.strip(), flush=True)
        problems += check(name)
    print("\n".join(problems) or "ok: the agent gets its servers, and its task is held without")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
