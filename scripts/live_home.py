#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Runs a copy of the built project for scripts/check_home_page.js,
scripts/check_live_inbox.js and scripts/check_restart.js, with made-up tasks.

usage: scripts/live_home.py <port> tasks|asks|none|missing|ready [yes|no]

`tasks` has tasks in progress and some that are over, `asks` has two that ask something and one that
will, `none` only some that are over. With
`missing` and `ready` there is no task yet, and a key is not set or all is there. `no` turns the
live pages off. The agent is a stand-in for the claude CLI, so nothing is asked of a model. It does
something new every second until it is told to end its turn.

Each line on stdin is a command: `end <task>` ends the turn of its agent, `kill` ends the service
with `kill -9`, `stop` as a person does, `start` starts it again, and `show missing` starts it with the tasks of another kind.
Says `ready` once it answers. The end of stdin ends all and removes the copy.
"""

import json
import os
import shutil
import signal
import socket
import sys
import tempfile
import time
import urllib.request

import kill_rounds

AGENT = r'''#!/usr/bin/env python3
import json, os, sys, time
ENDS = "ENDS_AT"
def say(value): print(json.dumps(value), flush=True)
parent, key = os.getppid(), os.path.basename(os.getcwd())
for line in sys.stdin:
    if '"subtype":"initialize"' in line.replace(" ", ""):
        say({"type": "control_response", "response": {"subtype": "success", "request_id": "agents-initialize", "response": {}}})
        continue
    say({"type": "system", "subtype": "init", "session_id": "session-1"})
    n, end = 0, f"{ENDS}/{key}"
    asked = "Choose exactly one" in line
    while not asked and os.getppid() == parent and not os.path.exists(end):
        n += 1
        say({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"b{n}", "name": "Bash", "input": {"command": f"just test part_{n}"}}]}})
        time.sleep(1)
        say({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"b{n}", "content": "ok"}]}})
    if os.getppid() != parent: break
    if not asked: os.remove(end)
    text = json.dumps({"choice": "stage:build", "reason": "yes"}) if asked else "It is done."
    say({"type": "result", "subtype": "success", "result": text, "usage": {"input_tokens": 21000, "output_tokens": 1300}})
'''

ASK = {"name": "ok", "when": None, "prompt": "Is the plan right?", "outputs": "yes or no"}
BLUEPRINT = {
    "worker": "foreman",
    "start": [{"stage": "plan", "when": None}],
    "stages": [
        kill_rounds.stage("plan", [{"stage": "plan", "when": "No."}, {"stage": "build", "when": "Yes."}], gates=[ASK]),
        kill_rounds.stage("build", [{"stage": "verify", "when": None}]),
        kill_rounds.stage("verify", [{"stage": "end", "when": None}]),
    ],
}
MINUTE = 60000
PULL = "https://github.com/acme/app/pull/"
# The id, the title, minutes since its start, and the stage it is in or how it ended.
OPEN = [
    ("t-1", "Keep people signed in after an hour", 190, "ask"),
    ("t-2", "Show the price with tax in the cart", 95, "build"),
    ("t-3", "Send the invoice again on request, also for orders that are older than a year", 40, "plan"),
    ("t-4", "Search also finds words with a typo", 12, "verify"),
]
ASKS = [
    ("t-1", "Keep people signed in after an hour", 190, "ask"),
    ("t-2", "Show the price with tax in the cart", 95, "ask"),
    ("t-3", "Send the invoice again on request", 40, "plan"),
]
OVER = [
    ("t-01", "Let people change their address", 3000, "merged 41"),
    ("t-02", "The export has all columns", 2800, "done 42"),
    ("t-03", "Try the new font", 1500, "cancelled"),
]
FACTORY = """schemaVersion: "0.2.0"
name: shop
repositories:
  - owner: acme
    name: app
    deferred: true
workerDefaults:
  model: m
blueprint:
  worker: foreman
  start:
    to: plan
  stages:
    plan:
      worker: foreman
      prompt: Plan it.
      gates:
        ok:
          prompt: Is the plan right?
          outputs: yes or no
      to:
        - stage: plan
          when: The answer is no.
        - stage: build
          when: The answer is yes.
    build:
      worker: helper
      prompt: Build it.
      to: verify
    verify:
      worker: foreman
      prompt: Look at it.
      to: end
"""
CODER = """---
description: Writes code.
harness:
  type: claude-code
secrets: [HOME_CHECK_TRACKER_KEY]
mcpServers:
  tracker:
    url: https://tracker.example.com/mcp
    headers:
      Authorization: Bearer ${HOME_CHECK_TRACKER_KEY}
---
Do work.
"""


def journal(task, title, ago, state, workspace):
    at = int(time.time() * 1000) - ago * MINUTE
    records = []

    def add(kind, v=4, **data):
        nonlocal at
        at += 20000
        records.append({"v": v, "id": len(records) + 1, "task": task, "at": at, "kind": kind, "data": data})

    def through(stage):
        run = f"start/{len(records)}"
        add("RunEntered", runId=run, scope="start", worker="foreman")
        add("RunStarted", runId=run, worker="foreman", backend="claude-code", sessionId="s", workspace=workspace)
        add("RunTurnCompleted", runId=run, stage=stage, purpose="stage", turn=1, text="It is done.", transcript=None,
            usage={"inputTokens": 21000, "outputTokens": 1300, "totalTokens": 22300})

    def enter(before, stage):
        add("TransitionChosen", **{"from": before, "to": stage, "reason": "because"})
        add("StageEntered", stage=stage, attempt=1, mode="inline")

    add("TaskCreated", source="manual", target="foreman", blueprint=BLUEPRINT, prompt=f"# {title}\n\nAs in the issue.")
    enter("start", "plan")
    if state == "plan":
        return records
    through("plan")
    add("StageCompleted", stage="plan", outputs={"text": "The plan."})
    add("GateOpened", stage="plan", gate="ok", prompt=ASK["prompt"], reason=None)
    if state == "ask":
        return records
    add("GateAnswered", gate="ok", answer="yes", who="a person", through="here")
    enter("plan", "build")
    if state in ("build", "cancelled"):
        if state == "cancelled":
            add("TaskCancelled", reason="cancelled by a person")
        return records
    through("build")
    add("StageCompleted", stage="build", outputs={"text": "The change."})
    enter("build", "verify")
    if state == "verify":
        return records
    through("verify")
    how, number = state.split()
    add("StageCompleted", stage="verify", outputs={"text": "It is good.", "pullRequest": PULL + number})
    if how == "merged":
        add("GateOpened", stage="verify", gate="merge", prompt="Merge it", reason=None)
        add("GateAnswered", gate="merge", answer=f"Merged: {PULL}{number}", who="the service", through="here", merged=True)
    add("TransitionChosen", **{"from": "verify", "to": "end", "reason": "because"})
    add("TaskCompleted", outcome="completed")
    return records


def main():
    port, kind = int(sys.argv[1]), sys.argv[2]
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            sys.exit(f"something else listens on port {port}")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    base = os.path.realpath(tempfile.mkdtemp(prefix="factory-home-"))
    service = kill_rounds.Service(base)
    os.makedirs(base + "/ends")
    kill_rounds.write(base + "/bin/claude", AGENT.replace("ENDS_AT", base + "/ends"))
    os.chmod(base + "/bin/claude", 0o755)
    service.env.update(FACTORY_DASHBOARD_PORT=str(port), FACTORY_LIVE_PAGES=sys.argv[3] if len(sys.argv) > 3 else "yes")
    kill_rounds.write(base + "/tree/factory.yaml", FACTORY)
    kill_rounds.write(base + "/tree/workers/helper/worker.md", CODER)

    def show(kind):
        shutil.rmtree(service.data, ignore_errors=True)
        service.env.pop("HOME_CHECK_TRACKER_KEY", None)
        if kind != "missing":
            service.env["HOME_CHECK_TRACKER_KEY"] = "made-up-key-4711"
        tasks = {"tasks": OVER + OPEN, "asks": OVER + ASKS, "none": OVER}.get(kind, [])
        for task, title, ago, state in tasks:
            records = journal(task, title, ago, state, f"{service.data}/workspaces/{task}")
            path = f"{service.data}/journal/{task}.jsonl"
            kill_rounds.write(path, "".join(json.dumps(r) + "\n" for r in records))
            os.utime(path, (records[-1]["at"] / 1000,) * 2)

    def start():
        pid = service.start()
        for _ in range(600):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5).read()
                print("ready", flush=True)
                return pid
            except OSError:
                time.sleep(0.1)
        sys.exit("the dashboard does not answer:\n" + kill_rounds.read(base + "/out"))

    try:
        show(kind)
        pid = start()
        for line in sys.stdin:
            command, _, task = line.strip().partition(" ")
            if command == "end":
                kill_rounds.write(f"{base}/ends/{task}", "")
            elif command == "kill":
                service.kill(pid)
                print("killed", flush=True)
            elif command == "stop":
                service.stop(pid)
                print("stopped", flush=True)
            elif command == "start":
                pid = start()
            elif command == "show":
                service.kill(pid)
                show(task)
                pid = start()
    finally:
        service.remove()


if __name__ == "__main__":
    main()
