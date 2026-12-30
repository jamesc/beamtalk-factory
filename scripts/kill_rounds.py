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

The tasks are of seven kinds, told apart by the start of their id:

t-  no blueprint: one turn
b-  a blueprint with a loop and one bad routing choice
n-  a stage of another worker, and one with stages of its own
g-  waits at a gate until a person answers
c-  its routing turn never ends, so a person has to cancel it in that turn
h-  is held after three bad choices, and goes on once a person retries it
x-  its first stage has an entry check, which passes once the agent has looked at its failure,
    and an exit check, which fails twice, each time on a new commit, and then passes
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
RUNS = ["RunEntered", "RunStarted", "CheckStarted"]


def stage(name, to, worker="foreman", scope=None, gates=()):
    return {"name": name, "displayName": None, "description": None, "worker": worker, "inputs": None,
            "outputs": None, "prompt": f"Do {name}.", "scope": scope, "gates": list(gates), "to": to}


BLUEPRINT = {
    "worker": "foreman",
    "start": [{"stage": "one", "when": None}],
    "stages": [stage("one", [{"stage": "one", "when": "Once more."}, {"stage": "two", "when": "It is good."}]),
               stage("two", [{"stage": "end", "when": None}])],
}


# The foreman decides after `one`, `helper` drives the stages of `deep`, and the
# others are child runs.
NESTED = {
    "worker": "foreman",
    "start": [{"stage": "one", "when": None}],
    "stages": [
        stage("one", [{"stage": "deep", "when": "It is hard."}, {"stage": "end", "when": "It is done."}], "helper"),
        stage("deep", [{"stage": "two", "when": None}], "helper", {
            "worker": "helper",
            "start": [{"stage": "three", "when": None}],
            "stages": [stage("three", [{"stage": "four", "when": None}], "helper"),
                       stage("four", [{"stage": "end", "when": None}], "reviewer")]}),
        stage("two", [{"stage": "end", "when": None}]),
    ],
}
GATE = {"name": "ok", "when": None, "prompt": "May it go on?", "outputs": "yes or no"}
GATED = dict(BLUEPRINT, stages=[
    stage("one", [{"stage": "one", "when": "No."}, {"stage": "two", "when": "Yes."}], gates=[GATE]),
    BLUEPRINT["stages"][1]])
CHECKED = dict(BLUEPRINT, stages=[
    dict(stage("one", [{"stage": "two", "when": None}], "checked"),
         entryChecks=[{"run": "./ready", "in": None, "timeoutMs": None}],
         exitChecks=[{"run": "./ci", "in": None, "timeoutMs": None}]),
    BLUEPRINT["stages"][1]])
# Passes once the stage's agent has answered three times. It logs its processes, and one
# of them leaves its process group. Not on macOS: that has no `setsid`, and there the service
# can only find the processes of the group.
CI = """#!/bin/sh
key=$(basename "$(dirname "$PWD")")
now() { perl -MTime::HiRes=time -e 'printf "%d", time * 1000'; }
note() { echo "$(now) $1 $2 $key" >> 'LOG'; }
note check $$
$(command -v setsid) sleep 30 &
note check $!
sleep 1
echo looked
[ $(grep -c '"purpose":"stage"' "../../../journal/$key.jsonl") -ge 3 ]
"""
# Passes once the agent has looked at it, unless that has been asked for its work before.
READY = """#!/bin/sh
key=$(basename "$(dirname "$PWD")")
sleep 1
echo looked
grep -q '"purpose":"entry"' "../../../journal/$key.jsonl" && ! grep -q " stage-one:.* $key$" 'LOG'
"""
OVER = ("TaskCompleted", "TaskFailed", "TaskCancelled")


def turn(what):
    return ["RunTurnCompleted " + what]


def enter(name):
    return [f"TransitionChosen {name}", f"StageEntered {name}"]


def whole(name):
    return enter(name) + turn("stage-" + name) + ["StageCompleted " + name]


ONE = whole("one")
TWO = whole("two") + ["TransitionChosen end", "TaskCompleted"]
# What the journal of each kind of task must say, without the starts of runs.
WHOLE = {
    "t": ["TaskCreated", "StageEntered foreman", "RunTurnCompleted", "StageCompleted foreman", "TaskCompleted"],
    "b": ["TaskCreated"] + ONE + turn("route-one") + turn("again-one") + ONE + turn("route-one") + TWO,
    "n": (["TaskCreated"] + ONE + turn("route-one") + enter("deep") + whole("three") + whole("four")
          + ["TransitionChosen end", "StageCompleted deep"] + TWO),
    "g": ["TaskCreated"] + ONE + ["GateOpened", "GateAnswered"] + turn("route-one") + TWO,
    "c": ["TaskCreated"] + ONE + ["TaskCancelled"],
    "h": ["TaskCreated"] + ONE + turn("route-one") + 3 * turn("again-one") + TWO,
    "x": (["TaskCreated"] + enter("one") + ["CheckEnded failed"] + turn("entry-one") + ["CheckEnded passed"]
          + 2 * (turn("stage-one") + ["CheckEnded failed"]) + turn("stage-one")
          + ["CheckEnded passed", "StageCompleted one"] + TWO),
}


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
        self.told = []
        os.makedirs(self.copy)
        for name in ["_build", "src"]:
            shutil.copytree(f"{PROJECT}/{name}", f"{self.copy}/{name}")
        for name in ["src", "priv", "beamtalk.toml"]:
            copy = shutil.copytree if os.path.isdir(f"{PROJECT}/live/{name}") else shutil.copy
            os.makedirs(self.copy + "/live", exist_ok=True)
            copy(f"{PROJECT}/live/{name}", f"{self.copy}/live/{name}")
        # Without the lock file the first build looks up and builds every dependency again.
        for name in ["beamtalk.toml", "beamtalk.lock"]:
            shutil.copy(f"{PROJECT}/{name}", self.copy)
        # An agent doesn't get the variables of the service, so the path of the log
        # is written into it.
        first, rest = read(PROJECT + "/test/fixtures/slow_claude.sh").split("\n", 1)
        write(base + "/bin/claude", f"{first}\nFAKE_LOG='{self.log}'\n{rest}")
        os.chmod(base + "/bin/claude", 0o755)
        write(base + "/tree/factory.yaml", 'schemaVersion: "0.2.0"\nname: f\nrepositories:\n'
              "  - owner: acme\n    name: app\n    deferred: true\nworkerDefaults:\n  model: m\n")
        write(base + "/tree/workers/foreman/worker.md",
              "---\nworkerRole: foreman\nharness:\n  type: claude-code\n---\nDo work.\n")
        for name in ["helper", "reviewer"]:
            write(f"{base}/tree/workers/{name}/worker.md",
                  f"---\ndescription: {name}\nharness:\n  type: claude-code\n---\nDo work.\n")
        write(f"{base}/tree/workers/checked/worker.md",
              "---\ndescription: checked\nharness:\n  type: claude-code\nrequiredRepos:\n"
              "  - owner: acme\n    name: app\n---\nDo work.\n")
        write(base + "/permissions.yaml", "workers:\n  checked:\n    level: commands\n    commands:\n"
              "      - ./ci\n      - ./ready\n")
        for name, script in {"ci": CI, "ready": READY}.items():
            write(f"{base}/acme/app.git/{name}", script.replace("LOG", self.log))
            os.chmod(f"{base}/acme/app.git/{name}", 0o755)
        subprocess.run("git init -q -b main && git add -A && git -c user.name=t -c user.email=t@example.com"
                       " commit -q -m first", shell=True, check=True, cwd=base + "/acme/app.git")
        # The runner passes PATH on, but no settings of git.
        write(base + "/bin/git", f"#!/bin/sh\nexec '{shutil.which('git')}' -c"
              f" 'url.{base}/acme/.insteadOf=https://github.com/acme/' \"$@\"\n")
        os.chmod(base + "/bin/git", 0o755)
        self.env = dict(os.environ, FACTORY_ROOT=base + "/tree", FACTORY_DATA=self.data,
                        FACTORY_MAX_ATTEMPTS="100000", FACTORY_MAX_RUNS="8",
                        FACTORY_PERMISSIONS=base + "/permissions.yaml",
                        PATH=base + "/bin:" + os.environ["PATH"])

    def add_task(self, task):
        data = {"source": "manual", "prompt": "p", "target": "foreman"}
        if task[0] != "t":
            data["blueprint"] = {"n": NESTED, "g": GATED, "x": CHECKED}.get(task[0], BLUEPRINT)
        event = {"v": {"t": 1, "x": 10}.get(task[0], 2), "id": 1, "task": task, "at": int(time.time() * 1000),
                 "kind": "TaskCreated", "data": data}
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
        # The first start compiles the copy, which took up to 43 s on a runner with 342 files.
        end = time.time() + 180
        while time.time() < end and self.client.poll() in (None, 0):
            pid = self.pid()
            if pid:
                return pid
            time.sleep(0.05)
        sys.exit("the service did not start:\n" + read(self.base + "/out"))

    def kill(self, pid):
        os.kill(pid, signal.SIGKILL)
        self.client.kill()
        self.client.wait()
        # Else `start` could take it for the new one, as long as it is still ending.
        end = time.time() + 20
        while self.is_ours(pid) and time.time() < end:
            time.sleep(0.05)

    def stop(self, pid):
        """As a person does it, so that it ends its connections itself."""
        subprocess.run(["beamtalk", "workspace", "stop"], cwd=self.copy, env=self.env, check=True,
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        try:
            self.client.wait(30)
        except subprocess.TimeoutExpired:
            sys.exit("the service did not stop in time")
        end = time.time() + 20
        while self.is_ours(pid) and time.time() < end:
            time.sleep(0.05)

    def await_prompt(self):
        """Waits until an agent has got a prompt from this service."""
        before = len(self.prompts())
        end = time.time() + 20
        while len(self.prompts()) == before and time.time() < end:
            time.sleep(0.05)

    def prompts(self):
        return [a for a in self.agents() if a[1] == "prompt"]

    def tell_for(self, seconds, tasks):
        """Does what a person would do for the tasks that need one, until all are over."""
        end = time.time() + seconds
        said_at = 0
        while time.time() < end:
            open_tasks = [t for t in tasks if self.last(t)["kind"] not in OVER]
            if not open_tasks:
                return
            # One at a time. It isn't waited for, so the kill can come at any point of it.
            if not self.told or self.told[-1][1].poll() is not None:
                wanted = [f"Main answer: #({command})" for t in open_tasks for command in self.needs(t)]
                if wanted and time.time() - said_at > 1:
                    said_at = time.time()
                    self.tell(wanted)
            time.sleep(max(0, min(0.1, end - time.time())))

    def tell(self, commands):
        path = f"{self.base}/told-{len(self.told)}"
        write(path + ".in", "\n".join(commands) + "\n")
        with open(path + ".in") as given, open(path, "w") as out:
            self.told.append((path, subprocess.Popen(
                ["beamtalk", "workspace", "attach", "--no-color"], cwd=self.copy, env=self.env,
                stdin=given, stdout=out, stderr=out)))

    def answers(self):
        """All that the service said to these commands."""
        for _, client in self.told:
            try:
                client.wait(timeout=10)
            except subprocess.TimeoutExpired:
                client.kill()
        return "\n".join(read(path) for path, _ in self.told)

    def needs(self, task):
        if task[0] == "c":
            asked = [a for a in self.agents() if a[3] == task]
            return [f'"cancel", "{task}"'] if asked and asked[-1][1].startswith("route-one:") else []
        if task[0] == "h":
            turns = [e["data"] for e in self.events(task) or [] if e["kind"] == "RunTurnCompleted"]
            return [f'"retry", "{task}"'] if len(turns) == 4 else []
        if task[0] == "g":
            last = self.last(task)
            asked = f"ok@{last.get('id')}"
            return [f'"answer", "{task}", "{asked}", "go", "on"'] if last["kind"] == "GateOpened" else []
        return []

    def last(self, task):
        return (self.events(task) or [{"kind": ""}])[-1]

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

    def live_checks(self):
        """The processes of exit checks that are running."""
        found = command_lines({pid for _, what, pid, _ in self.agents() if what == "check"})
        return [pid for pid, line in found.items() if line.split()[1:] in (["/bin/sh", "./ci"], ["sleep", "30"])]

    def remove(self):
        pid = self.pid()
        if pid:
            os.kill(pid, signal.SIGKILL)
        for meta in glob.glob(WORKSPACES + "/*/metadata.json"):
            if f'"{self.copy}"' in read(meta):
                shutil.rmtree(os.path.dirname(meta), ignore_errors=True)
                if os.path.exists(os.path.dirname(meta) + ".lock"):
                    os.remove(os.path.dirname(meta) + ".lock")
        # A killed service leaves the file that says where it is.
        for entry in glob.glob(os.path.expanduser("~/.factory/services/*.json")):
            if f'"{self.data}"' in read(entry):
                os.remove(entry)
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
    named = names_of(events)
    found = [] if named == WHOLE[task[0]] else [f"{task}: the journal says {named}"]
    if [e["id"] for e in events] != list(range(1, len(events) + 1)):
        found.append(f"{task}: ids are not in sequence")
    if kinds[-1] not in OVER:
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
    if "unanswered" in said:
        found.append(f"{task}: its agent was not told the answer at the gate")
    if "blind" in said:
        found.append(f"{task}: its agent could not find the journal")
    # With a blueprint the agent logs what it was asked and how many turns the
    # journal had then. That must be the very turn that was recorded next.
    turns = [n.split()[-1] for n in named if n.startswith("RunTurnCompleted")]
    if task[0] == "c":
        turns.append("route-one")
    for what in said:
        name, colon, count = what.partition(":")
        if colon and turns[int(count):int(count) + 1] != [name]:
            found.append(f"{task}: was asked {name} when {count} turns were recorded, which are {turns}")
    outputs = [e["data"]["outputs"].get("text") for e in events if e["kind"] == "StageCompleted"]
    texts = [e["data"].get("text") for e in events if name_of(e).startswith("RunTurnCompleted stage-")]
    if task[0] == "n":
        # `deep` hands over what its last stage did.
        texts[3:3] = texts[2:3]
    if task[0] == "x":
        # Only the last answer counts, the one after which the check passed.
        texts[0:2] = []
    if task[0] != "t" and (outputs != texts or None in texts):
        found.append(f"{task}: the outputs {outputs} are not what the agents said: {texts}")
    return found


def name_of(event):
    """The kind of an event, and of which stage or turn it is."""
    data = event["data"]
    if data.get("purpose"):
        return f"{event['kind']} {data['purpose']}-{data['stage']}"
    named = {"StageEntered": "stage", "CheckEnded": "result", "StageCompleted": "stage", "TransitionChosen": "to"}.get(event["kind"])
    return f"{event['kind']} {data[named]}" if named else event["kind"]


def names_of(events):
    """The names of all but the starts of runs.

    A question asked once more is `again-`, not `route-`. A new attempt of
    another worker, and of a task without a blueprint, enters the stage again,
    which counts as one.
    """
    names = []
    entered = None
    for name in [name_of(e) for e in events if e["kind"] not in RUNS]:
        if name.startswith("StageEntered"):
            if name == entered:
                continue
            entered = name
        elif name.startswith("StageCompleted"):
            entered = None
        again = name.replace(" route-", " again-")
        names.append(again if names and names[-1] in (name, again) and again != name else name)
    return names


def timeline_of(service, task):
    """What the journal and the agents say about a task, in order of time."""
    lines = [(e["at"], f"journal {e['kind']} {e['data'].get('reason') or ''}") for e in service.events(task) or []]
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
        # Of thirteen tasks nine have a blueprint.
        tasks = [f"{'txtngtbtbngch'[n % 13]}-{n:03}" for n in range(count)]
        for task in tasks:
            service.add_task(task)
        for n in range(rounds):
            pid = service.start()
            if n % 3 == 0:
                # Often still starting, which takes about two seconds.
                time.sleep(random.uniform(0.5, 3))
            else:
                service.await_prompt()
                service.tell_for(random.uniform(0, 4), tasks)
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
        service.tell_for(60 + 2 * count, tasks)
        answers = service.answers()
        problems += [f"process {p} of an exit check was left" for p in service.live_checks()]
        for task in tasks:
            ended = service.last(task)["kind"]
            if f"task {task} is cancelled" in answers and ended != "TaskCancelled":
                problems.append(f"{task}: was said to be cancelled, but ends with {ended}")
            answered = "GateAnswered" in [e["kind"] for e in service.events(task) or []]
            if f"the answer is sent; task {task} continues" in answers and not answered:
                problems.append(f"{task}: its answer was said to be sent, but is not")
        for task in tasks:
            found = problems_of(service, task)
            problems += found + (timeline_of(service, task) if found else [])
        kinds = [e["kind"] for t in tasks for e in service.events(t) or []]
        print({k: kinds.count(k) for k in sorted(set(kinds))})
        agents = service.agents()
        if not agents:
            problems.append("no agent logged anything, so nothing could be checked with their log")
        print("agents:", {w: sum(1 for a in agents if a[1] == w) for w in ("start", "prompt", "done")})
        said = {w: answers.count(w) for w in ("is cancelled", "had finished before", "paused; nothing", "is sent", "Error")}
        print(f"{len(service.told)} times something was typed:", said)
    finally:
        service.remove()
    print("\n".join(problems) or "ok: every task ended exactly once")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
