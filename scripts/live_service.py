#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Runs a copy of the built project with live pages, for scripts/check_live_page.js.

usage: scripts/live_service.py <port> [rounds] [yes|no]

One task, `t-long`, whose journal has already gone through `rounds` rounds of building and
checking (16 records each), with an agent at work that does something new every second. It is a
stand-in for the claude CLI, so nothing is asked of a model. `no` turns the live pages off.

Each line on stdin is a command: `kill` ends the service with `kill -9`, `start` starts it again.
Says `ready` once it answers. The end of stdin ends all and removes the copy.
"""

import json
import os
import signal
import socket
import sys
import tempfile
import time
import urllib.request

import kill_rounds

AGENT = r'''#!/usr/bin/env python3
import json, os, sys, time
def say(value): print(json.dumps(value), flush=True)
for line in sys.stdin:
    if '"subtype":"initialize"' in line.replace(" ", ""):
        say({"type": "control_response", "response": {"subtype": "success", "request_id": "agents-initialize", "response": {}}})
        continue
    say({"type": "system", "subtype": "init", "session_id": "session-1"})
    # Ends with the service.
    parent, n = os.getppid(), 0
    while os.getppid() == parent:
        n += 1
        say({"type": "assistant", "message": {"content": [{"type": "text", "text": f"Now I look at file {n}."},
             {"type": "tool_use", "id": f"t{n}", "name": "Read", "input": {"file_path": f"src/part_{n}.bt"}},
             {"type": "tool_use", "id": f"b{n}", "name": "Bash", "input": {"command": f"just test {n}"}}]}})
        time.sleep(1)
        say({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{n}", "content": "NOT SHOWN"}]},
             "tool_use_result": {"type": "text", "file": {"numLines": n}}})
        out = "\n".join(f"test {n}.{i} <b>ok</b>" for i in range(1, 13))
        say({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"b{n}", "content": out}]},
             "tool_use_result": {"stdout": out, "stderr": ""}})
'''

BUILD = kill_rounds.stage("build", [{"stage": "verify", "when": None}])
VERIFY = kill_rounds.stage("verify", [{"stage": "build", "when": "It is wrong."}, {"stage": "end", "when": "It is right."}])
BLUEPRINT = {"worker": "foreman", "start": [{"stage": "build", "when": None}], "stages": [BUILD, VERIFY]}
LONG = "I changed how the sign-in keeps its session, and looked at each place that reads it. " * 12


def journal(rounds, workspace):
    """The records of a task that went from `verify` back to `build` that often, the first an hour ago for each."""
    at = int(time.time() * 1000) - rounds * 600000 - 60000
    records = []

    def add(kind, v=4, **data):
        nonlocal at
        at += 30000
        records.append({"v": v, "id": len(records) + 1, "task": "t-long", "at": at, "kind": kind, "data": data})

    def turn(stage, purpose, text):
        # The service numbers its own from the start, and two runs never have the same id.
        run = f"start/{1000 + len(records)}"
        add("RunEntered", runId=run, scope="start", worker="foreman")
        add("RunStarted", runId=run, worker="foreman", backend="claude-code", sessionId="s", workspace=workspace)
        add("RunTurnCompleted", runId=run, stage=stage, purpose=purpose, turn=1, text=text, transcript=None,
            usage={"inputTokens": 21000, "outputTokens": 1300, "totalTokens": 22300})

    add("TaskCreated", source="manual", target="foreman", blueprint=BLUEPRINT,
        prompt="# Keep people signed in\n\nThe session ends after an hour.\n\n" + LONG)
    came = "start"
    for n in range(rounds):
        for stage in ("build", "verify"):
            add("TransitionChosen", **{"from": came, "to": stage, "reason": f"round {n + 1}: the tests of the session fail"})
            add("StageEntered", stage=stage, attempt=1, mode="inline")
            turn(stage, "stage", f"## Round {n + 1}\n\n{LONG}")
            add("StageCompleted", stage=stage, outputs={"text": f"Round {n + 1}, {stage}. {LONG}"})
            came = stage
        add("RunTurnCompleted", runId="start/2", stage="verify", purpose="route", turn=n + 2, text="{}", transcript=None,
            usage={"inputTokens": 900, "outputTokens": 40, "totalTokens": 940})
    add("TransitionChosen", **{"from": came, "to": "build", "reason": "once more"})
    return "".join(json.dumps(r) + "\n" for r in records)


def main():
    port, rounds = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 10
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            sys.exit(f"something else listens on port {port}")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    base = os.path.realpath(tempfile.mkdtemp(prefix="factory-live-"))
    service = kill_rounds.Service(base)
    kill_rounds.write(base + "/bin/claude", AGENT)
    os.chmod(base + "/bin/claude", 0o755)
    service.env.update(FACTORY_DASHBOARD_PORT=str(port), FACTORY_LIVE_PAGES=sys.argv[3] if len(sys.argv) > 3 else "yes",
                       FACTORY_MAX_STAGES="1000")
    kill_rounds.write(f"{service.data}/journal/t-long.jsonl", journal(rounds, service.data + "/workspaces/t-long"))

    def start():
        pid = service.start()
        for _ in range(600):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/tasks/t-long", timeout=5).read()
                print("ready", pid, flush=True)
                return pid
            except OSError:
                time.sleep(0.1)
        sys.exit("the dashboard does not answer:\n" + kill_rounds.read(base + "/out"))

    try:
        pid = start()
        for line in sys.stdin:
            if line.strip() == "kill":
                service.kill(pid)
                print("killed", flush=True)
            elif line.strip() == "start":
                pid = start()
    finally:
        service.remove()


if __name__ == "__main__":
    main()
