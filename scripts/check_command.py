#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Runs each command of `factory` against a real service.

usage: scripts/check_command.py <command>

`just check-cli` builds the command from cli/ and gives it to this. It starts a copy
of the built project with `beamtalk run .` and the stand-in for the claude CLI
(test/fixtures/slow_claude.sh), and uses the command as a script and as a person at a
terminal would.
"""

import json
import os
import pty
import signal
import subprocess
import sys
import tempfile
import time

from kill_rounds import PROJECT, Service, read, write

failures = []


def check(what, ok, seen):
    print(("ok    " if ok else "WRONG ") + what, flush=True)
    if not ok:
        failures.append(what)
        print(f"      {seen}", flush=True)


class Command:
    def __init__(self, path, service):
        self.path = path
        self.service = service

    def __call__(self, *args, cwd=None):
        """The exit code, the output and the errors, without a terminal."""
        done = subprocess.run([self.path, *args], cwd=cwd or self.service.copy, capture_output=True,
                              text=True, stdin=subprocess.DEVNULL, timeout=90)
        return done.returncode, done.stdout, done.stderr

    def json(self, *args):
        code, out, err = self(*args, "--json")
        try:
            return code, json.loads(out)
        except ValueError:
            return code, {"no json": out + err}

    def typing(self, answer, *args):
        """The exit code and what is on the screen when `answer` is typed at the question."""
        pid, screen = pty.fork()
        if pid == 0:
            os.chdir(self.service.copy)
            os.execv(self.path, [self.path, *args])
        shown = b""
        end = time.time() + 60
        while b"[y/N]" not in shown and time.time() < end:
            try:
                shown += os.read(screen, 4096)
            except OSError:
                break
        os.write(screen, answer.encode() + b"\n")
        while True:
            try:
                more = os.read(screen, 4096)
            except OSError:
                break
            if not more:
                break
            shown += more
        _, status = os.waitpid(pid, 0)
        os.close(screen)
        return os.waitstatus_to_exitcode(status), shown.decode(errors="replace")

    def await_status(self, task, status):
        """The task once it has this status, or as it was last seen."""
        seen = {}
        end = time.time() + 60
        while time.time() < end:
            _, answer = self.json("status")
            seen = {t["id"]: t for t in answer.get("tasks", [])}
            if seen.get(task, {}).get("status") == status:
                break
            time.sleep(0.5)
        return seen.get(task, {})


def check_all(factory, service, base):
    code, out, err = factory("status")
    check("without a service the exit code is 3", code == 3 and "beamtalk run ." in err, (code, out, err))

    for task in ["g-111111", "g-222222", "c-333333", "h-444444"]:
        service.add_task(task)
    service.start()
    end = time.time() + 30
    while factory("status")[0] != 0 and time.time() < end:
        time.sleep(0.5)

    told = open(base + "/told", "w+")
    watch = subprocess.Popen([factory.path, "watch"], cwd=service.copy, stdin=subprocess.DEVNULL,
                             stdout=told, stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(4)
    code, answer = factory.json("start", "say hello")
    check("start answers the id", code == 0 and "id" in answer and "definition" in answer, (code, answer))
    started = answer.get("id", "none")
    code, out, err = factory("watch", started)
    check("watch of a task ends with it", code == 0 and "completed" in out, (code, out, err))
    name = str(service.events(started)[0]["data"].get("number", "none"))
    end = time.time() + 20
    while f"{name}  is completed" not in read(told.name) and time.time() < end:
        time.sleep(0.5)
    out = read(told.name)
    check("watch follows a task from its start to its end",
          f"{name}  is new: say hello" in out and f"{name}  is completed" in out, out)
    code, out, err = factory("diff", started)
    check("diff works for a task that is over", code == 0, (code, out, err))
    code, out, err = factory("open", name)
    check("open takes the number and says the address", code == 0 and out.strip().endswith("/tasks/" + started), (code, out, err))

    code, out, err = factory("start", "p")
    check("start refuses a text that is open", code == 1 and "--again" in err, (code, out, err))
    code, out = factory.typing("n", "start", "p")
    check("start asks a person about it", code == 1 and "Start another one?" in out, (code, out))
    code, answer = factory.json("start", "--again", "p")
    check("start --again starts it", code == 0 and "id" in answer, (code, answer))
    again = answer.get("id", "none")

    first = factory.await_status("g-111111", "gate")
    second = factory.await_status("g-222222", "gate")
    factory.await_status("h-444444", "held")
    code, out, err = factory("status")
    long = [line for line in out.split("\n") if len(line) > 80]
    check("status shows the tasks in 80 columns", code == 0 and "gate ok asks" in out and not long,
          (code, out, err))
    code, answer = factory.json("start", "look at it", "--after", "g-111111")
    waiting = answer.get("id", "none")
    task = factory.await_status(waiting, "waiting")
    code2, out, err = factory("status")
    check("start --after waits for the other task",
          code == 0 and task.get("status") == "waiting" and "after: g-111111 (waiting)" in out,
          (code, answer, task, out, err))
    code, out, err = factory("retry", waiting, "--without", "g-111111")
    code2, out2, err2 = factory("watch", waiting)
    check("retry --without lets it go on", code == 0 and "no longer waits" in out and "completed" in out2,
          (code, out, err, code2, out2, err2))
    code, out, err = factory("start", "p2", "--after", "nope")
    check("start --after refuses an unknown task", code == 1 and "there is no task 'nope'" in err, (code, out, err))

    code, out, err = factory("status", cwd=base)
    check("the only service is found from any folder", code == 0, (code, out, err))

    code, out, err = factory("approve", "g-111111")
    check("approve needs the question or a terminal", code == 2 and "--question" in err, (code, out, err))
    code, out, err = factory("answer", "g-111111", "yes", "--question", "1")
    check("an answer to another question is refused", code == 1, (code, out, err))
    code, out = factory.typing("n", "approve", "g-111111")
    check("approve does nothing without a yes", code == 1 and "May it go on?" in out, (code, out))
    code, out = factory.typing("y", "approve", "g-111111")
    check("approve shows the question and asks", code == 0 and "goes on" in out, (code, out))
    code, out, err = factory("revise", "g-222222", "once", "more", "--question",
                             str((second.get("gate") or {}).get("event", 0)))
    check("revise with the question", code == 0, (code, out, err, first))
    answers = [e["data"]["answer"] for t in ["g-111111", "g-222222"] for e in service.events(t)
               if e["kind"] == "GateAnswered"]
    check("the answers are in the journal", answers == ["approved", "revise: once more"], answers)

    code, out, err = factory("retry", "h-444444")
    check("retry lets a held task go on", code == 0 and "goes on" in out, (code, out, err))
    code, out = factory.typing("n", "cancel", "c-333333")
    check("cancel asks a person first", code == 1 and "for good?" in out, (code, out))
    code, out, err = factory("cancel", "c-333333")
    check("cancel", code == 0 and "is cancelled" in out, (code, out, err))
    code, out, err = factory("cancel", "c-333333")
    check("a task that is over can't be cancelled", code == 1, (code, out, err))
    factory("cancel", again)

    code, out, err = factory("status", "--all")
    over = out.partition("tasks that are over")[2]
    long = [line for line in out.split("\n") if len(line) > 80]
    check("status --all lists the tasks that are over",
          code == 0 and "completed" in over and "333333  cancelled" in over and not long, (code, out, err))

    check_plan(factory, service, base)

    code, out, err = factory("dance")
    check("wrong usage has the exit code 2", code == 2, (code, out, err))
    piped = subprocess.run(f"'{factory.path}' help | head -1", shell=True, capture_output=True, text=True,
                           timeout=60)
    check("the output can go to a program that ends first",
          piped.stdout.startswith("usage") and piped.stderr == "", (piped.stdout, piped.stderr))
    os.killpg(watch.pid, signal.SIGINT)
    try:
        watch.wait(timeout=10)
        check("Ctrl-C ends watch", True, "")
    except subprocess.TimeoutExpired:
        os.killpg(watch.pid, signal.SIGKILL)
        check("Ctrl-C ends watch", False, "still running after 10 s")


PLAN = """mission: Greetings
goal: The program greets.
waves:
  - name: build
    tasks:
      use: {text: Use the greeting., after: [make]}
      make: {text: Make the greeting.}
  - name: clean
    tasks:
      tidy: {text: Tidy up.}
"""


def check_plan(factory, service, base):
    plan = base + "/plan.yaml"
    write(plan, PLAN.replace("[make]", "[made]"))
    code, out, err = factory("mission", "start", plan)
    check("a plan with a mistake is refused", code == 1 and "'made', which is not in the plan" in err,
          (code, out, err))
    write(plan, PLAN)
    code, out = factory.typing("n", "mission", "start", plan)
    check("mission start asks first", code == 1 and "3 tasks in 2 waves" in out and "Start 3 tasks?" in out,
          (code, out))
    code, answer = factory.json("mission", "start", plan)
    ids = {t["name"]: t["id"] for t in answer.get("tasks", [])}
    check("mission start starts all tasks", code == 0 and len(ids) == 3, (code, answer))
    code, again = factory.json("mission", "start", plan)
    check("mission start starts none of them twice",
          code == 0 and {t["name"]: t["id"] for t in again.get("tasks", [])} == ids
          and not any(t["started"] for t in again["tasks"]), (code, again))
    code, out, err = factory("watch", ids.get("tidy", "none"))
    began = {name: [e["at"] for e in service.events(task) if e["kind"] == "RunStarted"][:1]
             for name, task in ids.items()}
    ended = {name: [e["at"] for e in service.events(task) if e["kind"] == "TaskCompleted"]
             for name, task in ids.items()}
    check("each task began when those it waits for were completed",
          code == 0 and ended["make"] <= began["use"] and ended["use"] <= began["tidy"] and ended["tidy"] != [],
          (code, out, err, began, ended))
    code, again = factory.json("mission", "start", plan)
    check("mission start knows completed tasks",
          code == 0 and [t["id"] for t in again.get("tasks", [])] == [ids["use"], ids["make"], ids["tidy"]],
          (code, again))


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: scripts/check_command.py <command>")
    base = os.path.realpath(tempfile.mkdtemp(prefix="factory-command-"))
    service = Service(base)
    try:
        check_all(Command(os.path.abspath(sys.argv[1]), service), service, base)
    finally:
        service.remove()
    if failures:
        sys.exit(f"{len(failures)} checks failed")
    print("all checks passed")


if __name__ == "__main__":
    main()
