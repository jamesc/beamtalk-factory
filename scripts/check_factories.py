#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Takes a real service from one factory to a list of two, and back.

usage: scripts/check_factories.py <command> [folder of a build from before the list]

Runs a copy of the built project with `beamtalk run .` and a stand-in for the claude CLI that also
logs which keys it gets. Tasks are open while the service is killed with `kill -9`: one from before the
list, and one in each factory. `just build-cli` makes the command. With the second argument it also
tries that this older build doesn't start on what the list has left.
"""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from check_command import Command, check, failures
from kill_rounds import PROJECT, Service, read, write

KEYS = {"CRATE_KEY": "key-of-crate-0001", "SHELF_KEY": "key-of-shelf-0002",
        "CRATE_TOKEN": "token-of-crate-0003", "SHELF_TOKEN": "token-of-shelf-0004"}


class Several(Service):
    def __init__(self, base):
        super().__init__(base)
        # The stand-in notes the made-up keys that it can see, and waits while there is a file `hold`.
        first, rest = read(base + "/bin/claude").split("\n", 1)
        write(base + "/bin/claude", f"{first}\necho \"$(basename \"$PWD\") $(env | grep -o 'key-of-[a-z]*\\|token-of-[a-z]*'"
              f" | sort -u | tr '\\n' ' ')\" >> '{base}/keys.log'\n"
              f"while [ -e '{base}/hold' ]; do sleep 0.1; done\n{rest}")
        for name in ["crate", "shelf"]:
            shutil.copytree(base + "/tree", f"{base}/src/{name}/factory")
            write(f"{base}/src/{name}/factory/factory.yaml",
                  read(base + "/tree/factory.yaml").replace("name: f\n", f"name: {name}\n"))
            foreman = f"{base}/src/{name}/factory/workers/foreman/worker.md"
            write(foreman, read(foreman).replace("harness:", "secrets: [API_KEY]\nharness:"))
            write(f"{base}/etc/{name}.yaml", f"keys: {{API_KEY: {name.upper()}_KEY}}\nreads: [acme/app]\npush:\n"
                  f"  acme/{name}:\n    token: {name.upper()}_TOKEN\n    ask: true\n")
        self.one = dict(self.env, **KEYS)
        self.several = {k: v for k, v in self.one.items() if k not in ("FACTORY_ROOT", "FACTORY_PERMISSIONS")}
        self.several["FACTORY_LIST"] = base + "/etc/factories.yaml"
        self.env = self.one

    def list(self, more=""):
        entries = "".join(f"  {n}:\n    definition: {self.base}/src/{n}\n    path: factory\n    permissions: {n}.yaml\n"
                          for n in ["crate", "shelf"])
        write(self.base + "/etc/factories.yaml", "factories:\n" + entries + more)

    def refused(self, copy=None):
        """What a service says that doesn't start."""
        done = subprocess.run(["beamtalk", "run", "."], cwd=copy or self.copy, env=self.env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=180)
        named = re.search(r"\S*startup\.log", done.stdout + done.stderr)
        return done.returncode, done.stdout + done.stderr + (read(named.group(0)) if named else "")

    def first(self, task):
        return json.loads(read(f"{self.data}/journal/{task}.jsonl").split("\n")[0])

    def over(self, tasks, seconds=90):
        end = time.time() + seconds
        while time.time() < end and any(self.last(t)["kind"] != "TaskCompleted" for t in tasks):
            time.sleep(0.2)
        return [self.last(t)["kind"] for t in tasks]

    def keys_of(self, task):
        return {word for line in read(self.base + "/keys.log").splitlines() if line.startswith(task + " ")
                for word in line.split()[1:]}


def started(factory, service):
    """The new service, once it answers."""
    pid = service.start()
    end = time.time() + 60
    while time.time() < end and factory("status")[0] == 3:
        time.sleep(0.3)
    return pid


def flat(text):
    return " ".join(text.split())


def check_all(factory, service, base, older):
    # --- One factory, as an older build leaves it: an open task without a name ---
    service.add_task("b-old")
    pid = started(factory, service)
    service.await_prompt()
    service.kill(pid)

    # --- The list, first without `olderTasks` ---
    service.env = service.several
    service.list()
    code, said = service.refused()
    check("without olderTasks it doesn't start, and shows the line",
          code != 0 and "olderTasks: crate" in said, (code, said[-1500:]))
    service.list("olderTasks: crate\n")
    pid = started(factory, service)
    code, answer = factory.json("factories")
    names = [f["name"] for f in answer.get("factories", [])]
    check("factories lists both", (code, names) == (0, ["crate", "shelf"]), (code, answer))
    code, out, err = factory("start", "Do it")
    check("start without a factory names them", code != 0 and "crate" in err and "shelf" in err, (code, out, err))
    tasks = []
    for name in ["crate", "shelf"]:
        code, answer = factory.json("start", "--factory", name, f"Work on {name}")
        task = answer.get("id")
        check(f"a task starts for {name}", code == 0 and task, (code, answer))
        tasks.append(task)
        record = service.first(task)
        check("its first record has the factory, in format 21",
              (record["v"], record["data"].get("factory")) == (21, name), record)

    # --- In the middle of all of them ---
    service.await_prompt()
    service.kill(pid)
    pid = started(factory, service)
    seen = service.over(["b-old"] + tasks)
    check("all three end after a kill -9", seen == ["TaskCompleted"] * 3, seen)
    for task, own in zip(tasks, ["crate", "shelf"]):
        check(f"the agents for {own} had the key of {own}, and no token",
              service.keys_of(task) == {f"key-of-{own}"}, service.keys_of(task))
    check("the older task had the key of crate", service.keys_of("b-old") <= {"key-of-crate"}, service.keys_of("b-old"))
    _, answer = factory.json("status", "--all", "--factory", "shelf")
    check("status of shelf has its task only", [t["id"] for t in answer.get("over", {}).get("tasks", [])] == tasks[1:], answer)

    # --- A broken definition stops its own factory only ---
    broken = base + "/src/shelf/factory/factory.yaml"
    good = read(broken)
    write(broken, "name: [\n")
    code, out, err = factory("start", "--factory", "shelf", "This can't start")
    check("shelf starts nothing with a broken definition", code == 1, (code, out, err))
    code, answer = factory.json("start", "--factory", "crate", "This can")
    check("crate goes on", code == 0 and service.over([answer.get("id")]) == ["TaskCompleted"], (code, answer))
    write(broken, good)

    # --- Back to one, with an open task of shelf ---
    write(base + "/hold", "")
    code, answer = factory.json("start", "--factory", "shelf", "Left open")
    left = answer.get("id")
    check("a task starts for shelf again", code == 0 and left, (code, answer))
    service.kill(pid)
    service.env = service.one
    turns = len(service.events(left) or [])
    pid = started(factory, service)
    end = time.time() + 30
    while time.time() < end:
        code, out, err = factory("status")
        if code == 0 and "belongs to the factory shelf" in flat(out):
            break
        time.sleep(0.5)
    check("without the list the task of shelf waits and says why", "belongs to the factory shelf" in flat(out), (code, out, err))
    check("nothing worked on it", len(service.events(left) or []) == turns, service.events(left))
    service.kill(pid)

    if older:
        old = base + "/older"
        os.makedirs(old + "/live")
        for name in ["_build", "src", "beamtalk.toml", "beamtalk.lock", "live/src", "live/priv", "live/beamtalk.toml"]:
            copy = shutil.copytree if os.path.isdir(f"{older}/{name}") else shutil.copy
            copy(f"{older}/{name}", f"{old}/{name}")
        code, said = service.refused(old)
        check("an older build doesn't start on these tasks", code != 0 and "from a newer build" in flat(said), (code, said[-1500:]))

    os.remove(base + "/hold")
    service.env = service.several
    started(factory, service)
    check("back on the list it ends", service.over([left]) == ["TaskCompleted"], service.last(left))


def main():
    command = os.path.abspath(sys.argv[1])
    older = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
    base = os.path.realpath(tempfile.mkdtemp(prefix="factories-"))
    os.environ["FACTORY_DASHBOARD_PORT"] = "0"
    service = Several(base)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    try:
        check_all(Command(command, service), service, base, older)
    finally:
        service.remove()
    sys.exit(f"{len(failures)} went wrong" if failures else 0)


if __name__ == "__main__":
    main()
