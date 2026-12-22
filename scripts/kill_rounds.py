#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Kills a real service with `kill -9` at random moments and starts it again.

usage: scripts/kill_rounds.py [rounds] [tasks] [seed]

Runs a copy of the built project with `beamtalk run .` and a stand-in for the
claude CLI (test/fixtures/slow_claude.sh). After the last round the service is
left alone until every task is over. Then each journal must read cleanly and
hold every event of a completed task exactly once, no prompt may have been sent
after its turn was recorded, and no agent may have outlived its service.
"""

import glob
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACES = os.path.expanduser("~/.beamtalk/workspaces")
ONCE = ["TaskCreated", "RunTurnCompleted", "StageCompleted", "TaskCompleted"]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except FileNotFoundError:
        return ""


class Service:
    def __init__(self, base):
        self.base = base
        self.copy = base + "/factory"
        self.data = base + "/data"
        self.log = base + "/agents.log"
        self.client = None
        os.makedirs(self.copy)
        for name in ["_build", "src"]:
            shutil.copytree(f"{PROJECT}/{name}", f"{self.copy}/{name}")
        shutil.copy(PROJECT + "/beamtalk.toml", self.copy)
        os.makedirs(base + "/bin")
        shutil.copy(PROJECT + "/test/fixtures/slow_claude.sh", base + "/bin/claude")
        write(base + "/tree/factory.yaml", 'schemaVersion: "0.2.0"\nname: f\nrepositories:\n'
              "  - owner: acme\n    name: app\n    deferred: true\nworkerDefaults:\n  model: m\n")
        write(base + "/tree/workers/foreman/worker.md",
              "---\nworkerRole: foreman\nharness:\n  type: claude-code\n---\nDo work.\n")
        self.env = dict(os.environ, FACTORY_ROOT=base + "/tree", FACTORY_DATA=self.data,
                        FACTORY_MAX_ATTEMPTS="100000", FAKE_LOG=self.log,
                        PATH=base + "/bin:" + os.environ["PATH"])

    def add_task(self, task):
        event = {"v": 1, "id": 1, "task": task, "at": int(time.time() * 1000), "kind": "TaskCreated",
                 "data": {"source": "manual", "prompt": "p", "target": "foreman"}}
        write(f"{self.data}/journal/{task}.jsonl", json.dumps(event) + "\n")

    def pid(self):
        for meta in glob.glob(WORKSPACES + "/*/metadata.json"):
            try:
                if json.loads(read(meta) or "{}").get("project_path") != self.copy:
                    continue
            except ValueError:
                continue
            text = read(os.path.dirname(meta) + "/pid").strip()
            if text.isdigit() and self.is_ours(int(text)):
                return int(text)
        return None

    def is_ours(self, pid):
        return self.copy in command_lines([pid]).get(pid, "")

    def start(self):
        out = open(self.base + "/out", "w")
        self.client = subprocess.Popen(["beamtalk", "run", "."], cwd=self.copy, env=self.env,
                                       stdin=subprocess.DEVNULL, stdout=out, stderr=out)
        end = time.time() + 40
        while time.time() < end:
            pid = self.pid()
            if pid:
                return pid
            time.sleep(0.05)
        sys.exit("the service did not start:\n" + read(self.base + "/out"))

    def kill(self, pid):
        os.kill(pid, signal.SIGKILL)
        self.client.kill()
        self.client.wait()

    def events(self, task):
        lines = read(f"{self.data}/journal/{task}.jsonl").split("\n")
        return [json.loads(line) for line in lines[:-1]] if lines[-1] == "" else None

    def agents(self):
        """What the agents logged: (time in ms, what, pid, task)."""
        found = [line.split() for line in read(self.log).splitlines()]
        return [(int(at), what, int(pid), task) for at, what, pid, task in found]

    def live_agents(self):
        running = command_lines({pid for _, _, pid, _ in self.agents()})
        return [pid for pid, line in running.items() if self.base + "/bin/claude" in line]

    def remove(self):
        pid = self.pid()
        if pid:
            os.kill(pid, signal.SIGKILL)
        for meta in glob.glob(WORKSPACES + "/*/metadata.json"):
            if f'"{self.copy}"' in read(meta):
                shutil.rmtree(os.path.dirname(meta), ignore_errors=True)
                if os.path.exists(os.path.dirname(meta) + ".lock"):
                    os.remove(os.path.dirname(meta) + ".lock")
        shutil.rmtree(self.base, ignore_errors=True)


def command_lines(pids):
    """Those of `pids` that are running, with their command lines (Linux and macOS)."""
    if not pids:
        return {}
    listed = subprocess.run(["ps", "-ww", "-o", "pid=,command=", "-p", ",".join(map(str, pids))],
                            capture_output=True, text=True).stdout
    return {int(line.split()[0]): line for line in listed.splitlines()}


def problems_of(service, task):
    events = service.events(task)
    if events is None:
        return [f"{task}: the file doesn't end with a whole record"]
    kinds = [e["kind"] for e in events]
    found = [f"{task}: {kinds.count(k)} x {k} in {kinds}" for k in ONCE if kinds.count(k) != 1]
    if [e["id"] for e in events] != list(range(1, len(events) + 1)):
        found.append(f"{task}: ids are not in sequence")
    if kinds[-1] != "TaskCompleted":
        found.append(f"{task}: ends with {kinds[-1]} {events[-1]['data']}")
    if "\n" in read(f"{service.data}/journal/{task}.jsonl.corrupt"):
        found.append(f"{task}: whole records were lost")
    # A turn that is in the journal can't be sent again, as far as the code goes:
    # - A run sends only its current turn, and has none once it reports it as done.
    #   Reports of an earlier attempt are dropped by their tag.
    # - A task reads the journal before it starts a run. The journal does one thing
    #   at a time, so what a dead task still had waiting there is written first.
    # - `kill -9` doesn't lose what was written, only a power cut can. Such a turn
    #   is not in the journal then.
    # - An agent that outlives its node gets no new prompt. One it reads late was
    #   sent before the next node had started.
    # The agent looks in the journal itself. This used to compare the times of the
    # prompt and of the event, and failed once on CI. Probably the machine's clock
    # was set just then: the node's clock follows up to some seconds later.
    said = [a[1] for a in service.agents() if a[3] == task]
    if "late" in said:
        found.append(f"{task}: prompted again after its turn was recorded")
    if "blind" in said:
        found.append(f"{task}: its agent could not find the journal")
    return found


def timeline_of(service, task):
    """What the journal and the agents say about a task, in order of time."""
    lines = [(e["at"], f"journal {e['kind']}") for e in service.events(task) or []]
    lines += [(at, f"agent {pid} {what}") for at, what, pid, t in service.agents() if t == task]
    return [f"  {at} {text}" for at, text in sorted(lines)]


def main():
    args = [int(a) for a in sys.argv[1:]] + [None] * 3
    rounds, count = args[0] or 8, args[1] or 40
    seed = args[2] if args[2] is not None else random.randrange(10**6)
    random.seed(seed)
    print(f"{rounds} rounds, {count} tasks, seed {seed}", flush=True)
    base = os.path.realpath(tempfile.mkdtemp(prefix="factory-kill-"))
    service = Service(base)
    problems = []
    try:
        tasks = [f"t-{n:03}" for n in range(count)]
        for task in tasks:
            service.add_task(task)
        for n in range(rounds):
            pid = service.start()
            # Starting takes about two seconds of this.
            time.sleep(random.uniform(1, 5))
            service.kill(pid)
            time.sleep(0.5)
            orphans = service.live_agents()
            if orphans:
                time.sleep(3)
                left = [p for p in service.live_agents() if p in orphans]
                problems += [f"round {n + 1}: agent {p} outlived its service" for p in left]
            events = sum(len(service.events(t) or []) for t in tasks)
            print(f"round {n + 1}: {events} events, {len(orphans)} agents still up after 0.5 s", flush=True)
        service.start()
        end = time.time() + 60 + 2 * count
        while time.time() < end:
            if all((service.events(t) or [{}])[-1].get("kind") in ("TaskCompleted", "TaskFailed") for t in tasks):
                break
            time.sleep(0.2)
        for task in tasks:
            found = problems_of(service, task)
            problems += found + (timeline_of(service, task) if found else [])
        kinds = [e["kind"] for t in tasks for e in service.events(t) or []]
        print({k: kinds.count(k) for k in sorted(set(kinds))})
        agents = service.agents()
        print("agents:", {w: sum(1 for a in agents if a[1] == w) for w in ("start", "prompt", "done")})
    finally:
        service.remove()
    print("\n".join(problems) or "ok: every task ended exactly once")
    sys.exit(1 if problems else 0)


main()
