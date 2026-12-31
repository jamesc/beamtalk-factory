#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Runs each command of `willow` against a real service.

usage: scripts/check_command.py <command>

`just check-cli` builds the command from cli/ and gives it to this. It starts a copy
of the built project with `beamtalk run .` and the stand-in for the claude CLI
(test/fixtures/slow_claude.sh), and uses the command as a script and as a person at a
terminal would.
"""

import glob
import json
import os
import pty
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from kill_rounds import PROJECT, WORKSPACES, Service, read, write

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


def check_images(factory, base):
    """The installed command starts programs: here stand-ins, so that nothing is built."""
    bin_dir = os.path.join(base, "image-bin")
    os.makedirs(bin_dir)
    for name, script in {"podman": "echo '[]'", "id": "echo 1500"}.items():
        write(os.path.join(bin_dir, name), f"#!/bin/sh\n{script}\n")
        os.chmod(os.path.join(bin_dir, name), 0o755)
    env = {**os.environ, "PATH": bin_dir + os.pathsep + os.environ["PATH"]}
    done = subprocess.run([factory.path, "image", "show"], env=env, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=90)
    check("image show asks podman", done.returncode == 1 and "there is no image yet" in done.stderr,
          (done.returncode, done.stdout, done.stderr))


def held_by_a_file(base):
    """Lets no agent end its turn while the file whose path it answers is there."""
    hold = base + "/hold"
    agent = read(base + "/bin/claude")
    held = agent.replace("\npause() {", f"\npause() {{ while [ -e '{hold}' ] && kill -0 $PPID; do sleep 0.2; done;")
    assert held != agent
    write(base + "/bin/claude", held)
    return hold


def check_all(factory, service, base):
    check_images(factory, base)
    code, out, err = factory("status")
    check("without a service the exit code is 3", code == 3 and "beamtalk run ." in err, (code, out, err))

    for task in ["g-111111", "g-222222", "c-333333", "h-444444"]:
        service.add_task(task)
    service.start()
    end = time.time() + 30
    while factory("status")[0] != 0 and time.time() < end:
        time.sleep(0.5)

    code, answer = factory.json("check")
    groups = {item["group"] for item in answer.get("items", [])}
    check("check lists what tasks need", code in (0, 1) and answer.get("ok") == (code == 0)
          and {"definition", "permissions"} <= groups, (code, answer))

    code, answer = factory.json("phone")
    check("phone says which phones get messages", code == 0 and answer.get("phones") == [] and answer.get("ready") is False,
          (code, answer))
    code, out, err = factory("phone", "test")
    check("phone test says what has to be set up", code == 1 and "willow-server remote" in err, (code, out, err))

    code, out, err = factory("check", "--definition", service.copy)
    check("check says what is wrong in another folder", code == 1 and "factory.yaml" in out, (code, out, err))

    told = open(base + "/told", "w+")
    watch = subprocess.Popen([factory.path, "watch"], cwd=service.copy, stdin=subprocess.DEVNULL,
                             stdout=told, stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(4)
    # `watch` asks once a second which tasks are open, so one that is over sooner could be missed.
    hold = held_by_a_file(base)
    write(hold, "")
    code, answer = factory.json("start", "say hello")
    check("start answers the id", code == 0 and "id" in answer and "definition" in answer, (code, answer))
    started = answer.get("id", "none")
    end = time.time() + 20
    while "  is new: say hello" not in read(told.name) and time.time() < end:
        time.sleep(0.2)
    os.remove(hold)
    code, out, err = factory("watch", started)
    check("watch of a task ends with it", code == 0 and is_done(out), (code, out, err))
    name = str(service.events(started)[0]["data"].get("number", "none"))
    end = time.time() + 20
    while f"{name}  is done" not in read(told.name) and time.time() < end:
        time.sleep(0.5)
    out = read(told.name)
    check("watch follows a task from its start to its end",
          f"{name}  is new: say hello" in out and f"{name}  is done" in out, out)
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

    code, out, err = factory("pause")
    check("pause has no new task start by itself", code == 0 and "No new task starts by itself" in out, (code, out, err))
    code, out, err = factory("status")
    check("status says so", "no new tasks: paused" in " ".join(out.split()), (code, out, err))
    code, out, err = factory("start", "while paused")
    check("start says why then", code == 1 and "--anyway" in err and "paused" in err, (code, out, err))
    code, out = factory.typing("n", "start", "while paused")
    check("start asks a person about it too", code == 1 and "Start it anyway?" in out, (code, out))
    code, answer = factory.json("start", "--anyway", "while paused")
    check("start --anyway starts it", code == 0 and "id" in answer, (code, answer))
    factory("cancel", answer.get("id", "none"))
    code, out, err = factory("resume")
    check("resume ends that", code == 0 and "New tasks start again" in out, (code, out, err))

    first = factory.await_status("g-111111", "gate")
    second = factory.await_status("g-222222", "gate")
    factory.await_status("h-444444", "held")
    code, out, err = factory("status")
    long = [line for line in out.split("\n") if len(line) > 80]
    check("status shows the tasks in 80 columns", code == 0 and "asks ok (question " in out and not long,
          (code, out, err))
    check("status begins with how much waits", out.startswith("3 things need you\n"), out)
    code, answer = factory.json("start", "look at it", "--after", "g-111111")
    waiting = answer.get("id", "none")
    task = factory.await_status(waiting, "waiting")
    code2, out, err = factory("status")
    check("start --after waits for the other task",
          code == 0 and task.get("status") == "waiting" and "after: g-111111 (waiting)" in out,
          (code, answer, task, out, err))
    code, out, err = factory("retry", waiting, "--without", "g-111111")
    code2, out2, err2 = factory("watch", waiting)
    check("retry --without lets it go on", code == 0 and "continues without g-111111" in out and is_done(out2),
          (code, out, err, code2, out2, err2))
    code, out, err = factory("start", "p2", "--after", "nope")
    check("start --after refuses an unknown task", code == 1 and "there is no task 'nope'" in err, (code, out, err))

    code, out, err = factory("status", cwd=base)
    check("the only service is found from any folder", code == 0, (code, out, err))

    code, out, err = factory("tell", "g-111111", "approved")
    told = [e["data"]["text"] for e in service.events("g-111111") if e["kind"] == "InstructionGiven"]
    check("what a task is told is recorded, and is no answer at a gate",
          code == 0 and "has your instruction" in out and told == ["approved"]
          and factory.await_status("g-111111", "gate").get("status") == "gate", (code, out, err, told))

    code, out, err = factory("ask", "g-111111", "approved?")
    asked = [e["kind"] for e in service.events("g-111111") if e["kind"].startswith("Question")]
    check("a question is answered by an agent, and is no answer at a gate",
          code == 0 and out.startswith("turn ")
          and asked == ["QuestionAsked", "QuestionPassedOn", "QuestionAnswered"]
          and factory.await_status("g-111111", "gate").get("status") == "gate", (code, out, err, asked))

    code, out, err = factory("stop", "g-111111")
    codeN, outN, errN = factory("stop", "g-111111", "--now")
    check("a stop at once is recorded too", codeN == 0 and "pauses in stage" in outN, (codeN, outN, errN))
    code2, out2, err2 = factory("stop", "g-111111", "--withdraw")
    check("a stop after the stage is recorded, and can be taken back",
          code == 0 and "once its question is answered" in out and code2 == 0 and "won't pause" in out2,
          (code, out, err, code2, out2, err2))

    code, out, err = factory("back", "g-111111", "one", "Again")
    check("a task that isn't held can't go back", code == 1 and "is not stuck or paused" in err, (code, out, err))

    code, out, err = factory("approve", "g-111111")
    check("approve needs the question or a terminal", code == 2 and "--question" in err, (code, out, err))
    code, out = factory.typing("Is it done?", "approve", "g-111111")
    check("a question typed at the prompt is answered, and the gate stays open",
          code == 1 and "question above is still open" in out and "turn " in out
          and factory.await_status("g-111111", "gate").get("status") == "gate", (code, out))
    code, out, err = factory("answer", "g-111111", "yes", "--question", "1")
    check("an answer to another question is refused", code == 1, (code, out, err))
    code, out = factory.typing("n", "approve", "g-111111")
    check("approve does nothing without a yes", code == 1 and "May it go on?" in out, (code, out))
    code, out = factory.typing("y", "approve", "g-111111")
    check("approve shows the question and asks", code == 0 and "continues" in out, (code, out))
    code, out, err = factory("revise", "g-222222", "once", "more", "--question",
                             str((second.get("gate") or {}).get("event", 0)))
    check("revise with the question", code == 0, (code, out, err, first))
    answers = [e["data"]["answer"] for t in ["g-111111", "g-222222"] for e in service.events(t)
               if e["kind"] == "GateAnswered"]
    check("the answers are in the journal", answers == ["approved", "revise: once more"], answers)

    code, out, err = factory("remove", "h-444444", "--yes")
    check("remove refuses a held task",
          code == 1 and "cancel it first" in " ".join(err.split()) and os.path.exists(service.data + "/journal/h-444444.jsonl"),
          (code, out, err))
    code, out, err = factory("retry", "h-444444")
    check("retry lets a held task go on", code == 0 and "continues" in out, (code, out, err))
    code, out = factory.typing("n", "cancel", "c-333333")
    check("cancel asks a person first", code == 1 and "for good?" in out, (code, out))
    code, out, err = factory("cancel", "c-333333")
    check("cancel", code == 0 and "is cancelled" in out, (code, out, err))
    code, out, err = factory("cancel", "c-333333")
    check("a task that is over can't be cancelled", code == 1, (code, out, err))
    factory("cancel", again)

    code, out, err = factory("status", "--all")
    over = out.partition("finished tasks")[2]
    long = [line for line in out.split("\n") if len(line) > 80]
    check("status --all lists the tasks that are over",
          code == 0 and "  done  " in over and "333333  cancelled" in over and not long, (code, out, err))

    check_review(factory, started)
    check_removal(factory, service, started, waiting)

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


def is_done(out):
    """What `watch` shows: that the task ends, or that it had ended when `watch` began."""
    return "  is done" in out or "  done  " in out


def check_review(factory, started):
    code, out, err = factory("review")
    long = [line for line in out.split("\n") if len(line) > 80]
    check("review looks back at the finished tasks",
          code == 0 and " finished tasks, " in out and "Tokens" in out and "Setup" in out and not long,
          (code, out, err))
    code, answer = factory.json("review", started)
    tasks = [t["id"] for t in answer.get("tasks", [])]
    setups = [s["version"] for s in answer.get("setups", [])]
    check("review of one task says which version it began with",
          code == 0 and tasks == [started] and len(setups) == 1 and len(setups[0] or "") == 7, (code, answer))
    code, out, err = factory("review", "--since", "1d")
    check("review --since", code == 0 and " finished tasks, " in out, (code, out, err))
    code, later = factory.json("review", "--since", str(answer["until"]))
    # A task that still ran at the first look may have ended since, and belongs here then.
    check("review goes on from the time of the last one",
          code == 0 and all(t["id"] != started and t["endedAt"] >= answer["until"] for t in later["tasks"]),
          (code, answer["until"], later))
    code, out, err = factory("review", "--since", "soon")
    check("review --since needs a time", code == 2, (code, out, err))


def check_removal(factory, service, started, waiting):
    def there(task):
        return [os.path.exists(f"{service.data}/{path}")
                for path in (f"journal/{task}.jsonl", f"sessions/{task}", f"workspaces/{task}")]

    def number(task):
        return service.events(task)[0]["data"].get("number") or 0

    last = max(number(name[:-6]) for name in os.listdir(service.data + "/journal") if name.endswith(".jsonl"))
    # Not one that is running: it can end before the removal, which then takes it as well.
    held = [t["id"] for t in factory.json("status")[1].get("tasks", []) if t["status"] in ("gate", "held")]
    code, out, err = factory("remove", started)
    check("remove needs --yes or a terminal", code == 2 and "--yes" in err and there(started)[0], (code, out, err))
    code, out = factory.typing("n", "remove", started)
    check("remove says what goes and asks", code == 1 and "full log, the sessions of its agents and working copy" in out and all(there(started)),
          (code, out))
    code, out = factory.typing("y", "remove", started)
    check("remove deletes the task", code == 0 and "is deleted" in out and not any(there(started)),
          (code, out, there(started)))
    code, answer = factory.json("remove", "--over", "1d", "--yes")
    check("remove --over leaves what is younger", code == 0 and answer.get("removed") == [], (code, answer))
    # A task that has just ended may still have its run for a moment. Then the answer is to try again.
    removed = set()
    for _ in range(20):
        code, answer = factory.json("remove", "--over", "0", "--yes")
        removed |= set(answer.get("removed", []))
        left = answer.get("left", [])
        if not left or not all("try again in a moment" in each["why"] for each in left):
            break
        time.sleep(0.5)
    check("remove --over deletes what is over",
          code == 0 and {waiting, "c-333333"} <= removed
          and not any(there(waiting) + there("c-333333")) and all(there(t)[0] for t in held),
          (code, answer))
    code, answer = factory.json("start", "after the removal")
    new = number(answer["id"]) if code == 0 else None
    check("a number is not given out again", new == last + 1, (last, new, answer))


PLAN = """mission: Greetings
goal: The program greets.
limits: {atOnce: 2, tasks: 4}
waves:
  - name: build
    tasks:
      use: {text: Use the greeting., after: [make]}
      make: {text: Make the greeting.}
      doc: {text: Describe the greeting.}
  - name: clean
    ask: true
    tasks:
      tidy: {text: Tidy up., ask: true}
"""


class MissionCheck:
    """One mission from its start to its end, whose service is killed all the time."""

    def __init__(self, factory, service, base):
        self.factory = factory
        self.service = service
        self.plan = base + "/plan.yaml"
        self.pid = None
        self.hold = held_by_a_file(base)

    def restart(self):
        try:
            self.service.kill(self.pid)
        except ProcessLookupError:
            self.tell_why(*self.show())
            sys.exit("the service had ended before it was killed; above is what it said")
        self.up()

    def up(self):
        self.pid = self.service.start()
        end = time.time() + 40
        while self.factory("status")[0] != 0:
            if time.time() > end:
                self.tell_why(*self.show())
                sys.exit("the service did not answer within 40 seconds; above is what it said")
            time.sleep(0.2)

    def show(self):
        """The exit code of `mission show`, and the mission."""
        return self.factory.json("mission", "show", "M1")

    def until(self, wanted, seconds=90):
        """The mission once `wanted` holds, or as it was last seen. Ends all if it wasn't even shown."""
        end = time.time() + seconds
        code, seen = self.show()
        while not (seen.get("id") and wanted(seen)) and time.time() < end:
            time.sleep(0.3)
            code, seen = self.show()
        if not (seen.get("id") and wanted(seen)):
            self.tell_why(code, seen)
            if not seen.get("id"):
                sys.exit("`willow mission show M1` did not show the mission; above is what it said last, and what the service said")
        return seen

    def tell_why(self, code, seen):
        """Prints what is known of a service that doesn't get where it should, before all of it is removed."""
        now = self.service.pid()
        print(f"      the last answer of `mission show`, with exit code {code}: {seen}")
        print(f"      the service was started as process {self.pid}, "
              + (f"and process {now} is running" if now else "and is not running"))
        logs = [self.service.base + "/out"]
        for meta in glob.glob(WORKSPACES + "/*/metadata.json"):
            if f'"{self.service.copy}"' in read(meta):
                logs += [os.path.dirname(meta) + "/" + name for name in ["startup.log", "workspace.log"]]
        for path in filter(os.path.exists, logs):
            print(f"      the end of {path}:")
            with open(path, errors="replace") as log:
                # Each question of the command leaves lines of the level `info`.
                lines = [line for line in log if '"level":"info"' not in line]
            print("".join(f"        {line}" for line in lines[-40:]), flush=True)

    def created(self):
        """Mission, name and try of every task in the journal of the tasks."""
        found = []
        for name in sorted(os.listdir(self.service.data + "/journal")):
            if name.endswith(".jsonl"):
                key = self.service.events(name[:-6])[0]["data"].get("mission")
                if key:
                    found.append((key["id"], key["name"], key["try"]))
        return sorted(found)

    def run(self):
        factory = self.factory
        self.up()
        write(self.plan, PLAN.replace("[make]", "[made]"))
        code, out, err = factory("mission", "start", self.plan)
        check("a plan with a mistake is refused", code == 1 and "'made', which is not in the plan" in err,
              (code, out, err))
        write(self.plan, PLAN)
        code, out = factory.typing("n", "mission", "start", self.plan)
        check("mission start shows the plan and asks",
              code == 1 and "4 tasks in 2 waves" in out and "Start this mission?" in out, (code, out))
        write(self.hold, "")
        code, answer = factory.json("mission", "start", self.plan)
        check("mission start", code == 0 and answer.get("id") == "M1", (code, answer))
        code, out, err = factory("mission", "start", self.plan)
        check("a mission with the same name isn't started again", code == 1 and "--again" in err, (code, out, err))

        for wait in [0, 0.2, 0.7, 1.5]:
            time.sleep(wait)
            self.restart()
        seen = self.until(lambda m: any(t["says"] == "running" for t in m["tasks"]))
        under = [t for t in seen["tasks"] if t["state"] == "started"]
        check("a killed mission goes on, with no more tasks at once than it may", 1 <= len(under) <= 2, seen)
        code, out, err = factory("status")
        check("status shows the mission and whose the tasks are",
              code == 0 and "M1  in progress" in out and "M1/" in out and max(map(len, out.split("\n"))) <= 80,
              (code, out, err))

        name = under[0]["name"]
        factory("cancel", under[0]["id"])
        seen = self.until(lambda m: m["questions"])
        asked = seen.get("questions")
        self.restart()
        again = self.until(lambda m: m["questions"]).get("questions")
        check("after a failed task it asks, and still does after a kill",
              len(asked) == 1 and asked == again and asked[0]["answers"] == ["again", "without"], (asked, again))
        number = str((asked or [{"number": 0}])[0]["number"])
        code, out, err = factory("answer", "M1", "yes", "--question", number)
        check("an answer in other words is refused", code == 1 and "again | without" in " ".join(err.split()), (code, out, err))
        code, out, err = factory("answer", "M1", "again: say it louder", "--question", number)
        check("answer lets it try again", code == 0, (code, out, err))
        factory("answer", "M1", "again: say it louder", "--question", number)
        self.restart()

        code, out, err = factory("mission", "pause", "M1")
        check("mission pause", code == 0, (code, out, err))
        time.sleep(1)
        before = self.created()
        os.remove(self.hold)
        self.restart()
        seen = self.until(lambda m: not any(t["state"] == "started" for t in m["tasks"]))
        time.sleep(6)
        check("a paused mission starts nothing, also after a kill",
              seen["status"] == "paused" and self.created() == before, (seen, before, self.created()))
        code, out, err = factory("mission", "resume", "M1")
        check("mission resume", code == 0, (code, out, err))
        for wait in [0.3, 1.1]:
            time.sleep(wait)
            self.restart()

        seen = self.until(lambda m: m["status"] == "paused")
        check("it pauses at the limit of tasks",
              seen["status"] == "paused" and "4 is the limit" in (seen["reason"] or ""), seen)
        code, out, err = factory("mission", "resume", "M1")
        check("resume needs a higher limit then", code == 1 and "pause again at once" in err, (code, out, err))
        code, out, err = factory("mission", "resume", "M1", "--tasks", "9")
        check("resume with a higher limit", code == 0, (code, out, err))
        self.restart()

        # The last wave asks, and then its task does.
        for wanted in ["may wave clean start, with tidy?", "may tidy start?"]:
            seen = self.until(lambda m: any(wanted in q["prompt"] for q in m["questions"]))
            asked = seen["questions"]
            before = self.created()
            self.restart()
            time.sleep(2)
            seen = self.until(lambda _: True, 0)
            check(f"it asks '{wanted}' once, and starts nothing without an answer",
                  len(asked) == 1 and seen["questions"] == asked and self.created() == before,
                  (asked, seen))
            code, out = factory.typing("y", "approve", "M1")
            check("approve lets it go on", code == 0 and wanted in " ".join(out.split()), (code, out))
            self.restart()

        seen = self.until(lambda m: any("goal" in q["prompt"] for q in m["questions"]))
        self.restart()
        code, out, err = factory("mission", "show", "M1")
        check("at the end it asks whether the goal is reached",
              "4 of 4 done" in out and "is the goal reached? The program greets." in out
              and max(map(len, out.split("\n"))) <= 80, (seen, out, err))
        print(out)
        code, out = factory.typing("y", "approve", "M1")
        check("approve ends the mission", code == 0 and "is the goal reached?" in out, (code, out))
        code, out, err = factory("watch", "M1")
        check("watch of a mission ends with it", code == 0 and "M1  done" in out, (code, out, err))
        wanted = sorted([("M1", n, 1) for n in ["doc", "make", "tidy", "use"]] + [("M1", name, 2)])
        check("no task was started twice", self.created() == wanted, (self.created(), wanted))
        self.check_cancel()

    def check_cancel(self):
        factory = self.factory
        write(self.plan, PLAN.replace("Greetings", "Farewell"))
        write(self.hold, "")
        factory.json("mission", "start", self.plan)
        self.service.kill(self.pid)
        self.up()
        code, out, err = factory("mission", "cancel", "M2")
        self.restart()
        end = time.time() + 40
        seen = {}
        while seen.get("status") != "cancelled" and time.time() < end:
            time.sleep(0.3)
            _, seen = factory.json("mission", "show", "M2")
        _, status = factory.json("status")
        check("mission cancel also ends its tasks, through a kill",
              code == 0 and seen.get("status") == "cancelled" and status.get("tasks") == [],
              (code, out, err, seen, status))


def check_install(built):
    """`install_command.sh` gives the command both names, and leaves other programs alone."""
    def install(folder):
        done = subprocess.run([os.path.join(PROJECT, "scripts/install_command.sh"), built, folder],
                              capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def says(path):
        done = subprocess.run([path, "help"], capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout

    with tempfile.TemporaryDirectory(prefix="factory-install-") as base:
        fresh = os.path.join(base, "a b")
        first = install(fresh)
        willow, factory = says(fresh + "/willow"), says(fresh + "/factory")
        check("install-cli installs `willow`, and `factory` does the same",
              first[0] == 0 and willow[0] == 0 and willow == factory and "usage: willow" in willow[1],
              (first, willow, factory))
        # As an install from before `willow` left it.
        os.remove(fresh + "/willow")
        os.remove(fresh + "/factory")
        shutil.copy(built, fresh + "/factory")
        again = [install(fresh), install(fresh)]
        check("it takes the place of an older `factory`, and can run again",
              [code for code, _ in again] == [0, 0] and says(fresh + "/factory") == willow, again)
        for name, code in [("willow", 1), ("factory", 0)]:
            other = os.path.join(base, name)
            os.mkdir(other)
            write(os.path.join(other, name), "#!/bin/sh\necho mine\n")
            seen = install(other)
            check(f"another program with the name {name} stays, and is named",
                  seen[0] == code and "another program" in seen[1]
                  and read(os.path.join(other, name)) == "#!/bin/sh\necho mine\n"
                  and os.path.exists(other + "/willow") and (code == 0 or os.listdir(other) == ["willow"]),
                  (seen, os.listdir(other)))


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: scripts/check_command.py <command>")
    check_install(os.path.abspath(sys.argv[1]))
    for part in [check_all, lambda *given: MissionCheck(*given).run()]:
        base = os.path.realpath(tempfile.mkdtemp(prefix="factory-command-"))
        service = Service(base)
        try:
            part(Command(os.path.abspath(sys.argv[1]), service), service, base)
        finally:
            service.remove()
    if failures:
        sys.exit(f"{len(failures)} checks failed")
    print("all checks passed")


if __name__ == "__main__":
    main()
