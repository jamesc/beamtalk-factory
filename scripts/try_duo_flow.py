#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Tries by hand what Willow would need from GitLab Duo's Developer flow. See docs/duo-trial.md.

usage: python3 scripts/try_duo_flow.py https://gitlab.com/my-group/my-test-project [option]

Without an option it looks at the project and the token, asks, and then runs one small task. Each option
tries one other thing instead, and asks first too. The token is a person's, with the scope `api`. It is
never an argument: the script takes it from the variable GITLAB_TOKEN, or asks for it without showing it.

It never merges, approves or deletes anything. It needs Python 3.9 or later and nothing else.
"""

import argparse
import base64
import getpass
import http.client
import json
import math
import os
import re
import secrets
import signal
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import warnings

FLOW = "developer/v1"
# Files, reading and writing in GitLab, commands, git. Not 6, MCP tools.
PRIVILEGES = [1, 2, 3, 4, 5]
LONG = 20000
AT_MOST = 4 * 1024 * 1024
WORKING = ("created", "running")
WAITING = ("input_required", "plan_approval_required", "tool_call_approval_required")
OVER = ("idle", "finished", "failed", "stopped")
CATEGORIES = ("stopped_part_way", "transient", "unknown", "user_fixable")
REFUSALS = ("insufficient_granular_scope", "insufficient_scope")
KNOWN = WORKING + WAITING + OVER + ("paused",)
ERRORS = REFUSALS + ("invalid_token", "repository_empty", "branch_deleted", "session_in_flight")
# With these GitLab says that it has done nothing. After any other answer nobody knows.
REFUSED = (400, 401, 403, 404, 405, 409, 422, 429)
KEY_SHAPE = re.compile(r"[A-Za-z0-9_.\-]{16,512}\Z")
# How GitLab's tokens begin, by its documentation of December 2026. Only a second net: the keys that
# the script reads are masked whatever they look like.
LOOKS_LIKE_KEY = re.compile(
    r"\bgl(?:pat|oas|dt|rtr?|cbt|ptt|ft|imt|agent|wt|soat|ffct)-[A-Za-z0-9_.\-]{8,}")
SESSIONS = """query($id: AiDuoWorkflowsWorkflowID!) { duoWorkflowWorkflows(workflowId: $id) { nodes {
  status goal %s
  mergeRequestLinks { nodes { linkType mergeRequest { iid webUrl } } } } } }"""
# What Willow copies of a session. The words are from GitLab's source of December 2026.
MESSAGES = """query($id: AiDuoWorkflowsWorkflowID!, $before: String) { duoWorkflowWorkflows(workflowId: $id) { nodes {
  latestCheckpoint { messages(last: 50, before: $before) { pageInfo { hasPreviousPage startCursor }
  nodes { messageType status content toolInfo timestamp } } } } } }"""
KINDS = ("agent", "user", "tool", "request", "system", "workflow_end")
ENDINGS = ("pending", "success", "failure", "timed_out", "cancelled")
MOST_PARTS = 400


class Stop(Exception):
    """The trial can't go on. The text is for the person."""


class Report:
    """Everything that is printed goes through here, and no key gets out.

    `say` is for the person alone. `ok`, `problem` and `note` are also for pasting: their texts are
    fixed ones of this script with numbers and `word`s, so nothing in them names the project.

    `running` says where a session may still be running, from before its start until it is known to be over."""

    def __init__(self):
        self.keys = []
        self.lines = []
        self.left = []
        self.running = None

    def hide(self, text):
        for key in sorted(self.keys, key=len, reverse=True):
            text = text.replace(key, "[key]")
        text = LOOKS_LIKE_KEY.sub("[key]", text)
        return "".join(c if c == "\n" or c.isprintable() else "?" for c in text)

    def say(self, text=""):
        print(self.hide(text), flush=True)

    def line(self, kind, text):
        text = self.hide(f"{kind + ':':<9}{text}")
        self.lines.append(text)
        print(text, flush=True)

    def ok(self, text):
        self.line("ok", text)

    def problem(self, text):
        self.line("problem", text)

    def note(self, text):
        self.line("note", text)

    def leave(self, text):
        """Something that the person can clean up. It can name the project, so it isn't for pasting."""
        if text not in self.left:
            self.left.append(text)

    def end(self):
        if self.lines:
            self.say("\n===== To paste: from here =====")
            for text in self.lines:
                self.say(text)
            self.say("===== to here =====")
        self.say("\nOnly for you, as it names the project. What you can clean up:")
        for text in ([self.running] if self.running else []) + self.left:
            self.say(f"- {text}")
        self.say("- A token that you made only for this: revoke it under Edit profile > Access > Personal access tokens.")
        self.say("- If you have set GITLAB_TOKEN in this terminal: unset it.")


def word(value, known):
    """A word of GitLab's that may be pasted: only one of `known`, as any other could name something."""
    text = value.lower() if isinstance(value, str) else ""
    return text if text in known else "(something else)"


def yes(value):
    return {True: "yes", False: "no"}[value] if isinstance(value, bool) else "GitLab doesn't say"


class NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect would take the key to another address."""

    def redirect_request(self, *_):
        return None


class Answer:
    def __init__(self, status, body):
        self.status = status
        self.body = body
        try:
            self.json = json.loads(body.decode("utf-8")) if body else None
        except (ValueError, RecursionError):
            self.json = None

    @property
    def fields(self):
        return self.json if isinstance(self.json, dict) else {}

    @property
    def reason(self):
        """GitLab's word for a refusal, such as `insufficient_granular_scope`, for pasting."""
        for name in ("error", "reason"):
            found = self.fields.get(name)
            if isinstance(found, str) and found in ERRORS:
                return f"{self.status} {found}"
        return str(self.status)

    @property
    def text(self):
        """What GitLab says, for the person alone."""
        found = [self.fields.get(n) for n in ("message", "error_description", "error")]
        return " / ".join(str(f) for f in found if f) or "(GitLab gave no text)"


class NoAnswer(Exception):
    """Nobody knows whether GitLab got the request. `hint` is for the person; `passes` if it may be better soon."""

    def __init__(self, why, hint="", passes=True):
        super().__init__(why)
        self.hint = hint
        self.passes = passes


class GitLab:
    """One key at one GitLab. The key is only ever sent to that address.

    An ordinary token can do all that its owner can. So `send` lets through only what reads, and what
    starts a session or sends it a message. `probes` is for a narrow key, to see what GitLab refuses."""

    WRITES = re.compile(r"/api/v4/ai/duo_workflows/workflows(/[0-9]+/resume)?")
    PROBES = (
        ("POST", re.compile(r"/api/v4/projects/[0-9]+/repository/branches")),
        ("PUT", re.compile(r"/api/v4/projects/[0-9]+/merge_requests/0/merge")),
    )

    def __init__(self, base, key, probes=False):
        self.base = base
        self.key = key
        self.probes = probes
        self.more = "failureCategory"
        handlers = [NoRedirects]
        if base.startswith("http://"):
            # Only for this machine. A proxy would see the key.
            handlers.append(urllib.request.ProxyHandler({}))
        self.opener = urllib.request.build_opener(*handlers)

    def may_send(self, method, path, body):
        if not path.startswith("/"):
            return False
        if method == "GET":
            return body is None
        if method == "POST" and path == "/api/graphql":
            return body.get("query") in (SESSIONS % "failureCategory", SESSIONS % "", MESSAGES)
        if method == "POST" and self.WRITES.fullmatch(path):
            return True
        return self.probes and any(method == m and p.fullmatch(path) for m, p in self.PROBES)

    def send(self, method, path, body=None, headers=None):
        if not self.may_send(method, path, body):
            raise Stop("The script was about to send something that it may not. It didn't send that.")
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("User-Agent", "duo-trial")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        # Unredirected, so that not even a handler for redirects would pass it on.
        for name, value in (headers or {"PRIVATE-TOKEN": self.key}).items():
            request.add_unredirected_header(name, value)
        try:
            try:
                response = self.opener.open(request, timeout=30)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                return Answer(response.status if hasattr(response, "status") else response.code, self.body(response))
        except (OSError, http.client.HTTPException, ValueError) as error:
            cause = getattr(error, "reason", error)
            hint = ""
            if isinstance(cause, ssl.SSLCertVerificationError):
                hint = ("GitLab's certificate can't be checked. With Python from python.org on a Mac, run "
                        "'Install Certificates.command' in its folder under Applications once.")
            elif isinstance(cause, socket.gaierror):
                hint = "The address isn't found. Is the network on?"
            raise NoAnswer(type(cause).__name__, hint) from None

    @staticmethod
    def body(response):
        """What was sent, up to a limit and within a minute, however slowly it comes."""
        until, found = time.monotonic() + 60, b""
        while len(found) < AT_MOST:
            part = response.read1(65536)
            if not part:
                break
            found += part
            if time.monotonic() > until:
                raise TimeoutError
        return found

    def get(self, path):
        return self.send("GET", "/api/v4" + path)

    def post(self, path, body):
        return self.send("POST", "/api/v4" + path, body)

    def git_push(self, path):
        """Asks as `git push` does at first, before it sends anything."""
        login = base64.b64encode(f"oauth2:{self.key}".encode()).decode()
        return self.send(
            "GET", f"/{path}.git/info/refs?service=git-receive-pack", headers={"Authorization": "Basic " + login}
        )

    def session(self, number):
        """`{status, goal, links}` of a session, or nil if this key doesn't see it."""
        asked = {"query": SESSIONS % self.more, "variables": {"id": f"gid://gitlab/Ai::DuoWorkflows::Workflow/{number}"}}
        answer = self.send("POST", "/api/graphql", asked)
        if answer.status != 200:
            raise NoAnswer(answer.reason, passes=answer.status >= 429)
        if answer.fields.get("errors") and self.more:
            # That field is an experiment of GitLab's, so it may be the one that is missing.
            self.more = ""
            return self.session(number)
        nodes = dig(answer.json, "data", "duoWorkflowWorkflows", "nodes")
        found = nodes[0] if isinstance(nodes, list) and nodes else None
        return found if isinstance(found, dict) and isinstance(found.get("status"), str) else None

    def messages(self, number):
        """`(messages, parts, are_more)` with what a session has, or nil in the place of the messages if GitLab doesn't give them."""
        found, before = [], None
        for part in range(1, MOST_PARTS + 1):
            asked = {"query": MESSAGES, "variables": {
                "id": f"gid://gitlab/Ai::DuoWorkflows::Workflow/{number}", "before": before}}
            answer = self.send("POST", "/api/graphql", asked)
            if answer.status != 200:
                raise NoAnswer(answer.reason, passes=answer.status >= 429)
            nodes = dig(answer.json, "data", "duoWorkflowWorkflows", "nodes")
            page = dig(nodes[0] if isinstance(nodes, list) and nodes else None, "latestCheckpoint", "messages")
            new = dicts(dig(page, "nodes"))
            if answer.fields.get("errors") or new is None:
                return None, part, False
            found = new + found
            before = dig(page, "pageInfo", "startCursor")
            if dig(page, "pageInfo", "hasPreviousPage") is not True or not before:
                return found, part, False
        return found, MOST_PARTS, True


def dig(value, *names):
    for name in names:
        value = value.get(name) if isinstance(value, dict) else None
    return value


def dicts(value):
    """`value` if it is a list of objects, or nil."""
    return value if isinstance(value, list) and all(isinstance(x, dict) for x in value) else None


def listed(answer):
    return dicts(answer.json) if answer.status == 200 else None


def is_number(value):
    return type(value) is int and value > 0


def quote(text):
    return urllib.parse.quote(str(text), safe="")


def address(text):
    """`(https://host, group/project)` of the project's address."""
    parts = urllib.parse.urlsplit(text)
    path = parts.path.split("/-/")[0].strip("/")
    path = path[:-4] if path.endswith(".git") else path
    is_here = parts.hostname in ("127.0.0.1", "localhost")
    if parts.scheme != "https" and not (parts.scheme == "http" and is_here):
        raise Stop("Give the project's address as the browser shows it, beginning with https://")
    if "@" in parts.netloc or not re.match(r"[\w.\-]+(/[\w.\-]+)+\Z", path):
        raise Stop("This isn't the address of a project, such as https://gitlab.com/my-group/my-test-project")
    return f"{parts.scheme}://{parts.netloc}", path


def key(report, variable, what):
    """The key from the variable, or typed without being shown."""
    found = os.environ.pop(variable, "").strip()
    if not found:
        with warnings.catch_warnings():
            # Without a terminal, getpass would warn and then show what is typed.
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                found = getpass.getpass(f"{what} ({variable}; it isn't shown): ").strip()
            except (getpass.GetPassWarning, EOFError):
                raise Stop(f"No way to ask for the key without showing it. Set {variable} instead.") from None
    if len(found) >= 8:
        report.keys.append(found)
    if not KEY_SHAPE.match(found):
        raise Stop(f"What was given for {variable} doesn't look like a key of GitLab.")
    return found


def confirmed(report, what):
    report.say()
    for text in what:
        report.say(text)
    try:
        answer = input('Type "yes" to do this, anything else to stop: ')
    except EOFError:
        answer = ""
    report.say()
    if answer.strip().lower() != "yes":
        raise Stop("Stopped. No flow was started.")


class Trial:
    def __init__(self, report, base, path, options):
        self.report = report
        self.base = base
        self.path = path
        self.options = options
        self.every = options.every
        self.mark = secrets.token_hex(3)
        self.file = f"willow-trial-{self.mark}.md"
        self.project = {}
        self.own = quote(path)
        self.shown = None  # the merge request that was looked at last

    # What starts nothing

    def look_at_project(self):
        report = self.report
        answer = self.read.get(f"/projects/{self.own}")
        if answer.status != 200:
            report.say(report.hide(f"GitLab says: {answer.text}")[:500])
            report.problem(f"the token can't read the project ({answer.reason})")
            raise Stop("Check the address and the scope of the token.")
        self.project = answer.fields
        self.id = self.project.get("id")
        self.branch = self.project.get("default_branch")
        if not is_number(self.id) or not isinstance(self.branch, str) or not self.branch:
            raise Stop("The project has no default branch. The flow needs a project with a first commit.")
        report.ok("the token can read the project")
        answer = self.read.get(f"/projects/{self.id}/repository/branches/{quote(self.branch)}")
        rules = answer.fields
        named = ("protected", "developers_can_push", "developers_can_merge")
        if answer.status != 200 or not all(isinstance(rules.get(n), bool) for n in named):
            report.problem(f"the rules of the default branch can't be read ({answer.reason})")
            is_closed = False
        elif rules["protected"] and not rules["developers_can_push"] and not rules["developers_can_merge"]:
            report.ok("a Developer can neither push to the default branch nor merge into it")
            is_closed = True
        else:
            can = [w for n, w in (("developers_can_push", "push to"), ("developers_can_merge", "merge into"))
                   if rules[n] or not rules["protected"]]
            report.problem(f"a Developer, and so the flow, can {' and '.join(can)} the default branch")
            is_closed = False
        if not is_closed and not self.options.open_default_branch:
            raise Stop(
                "Stopped, as the flow could change the default branch. Change that under Settings > Repository > "
                "Protected branches: only Maintainers may push and merge. Or add --open-default-branch."
            )

    def look_at_owner(self):
        """Whose token it is. A flow acts for a person."""
        report = self.report
        answer = self.read.get("/user")
        found = answer.fields.get("id") if answer.status == 200 else None
        self.person = found if is_number(found) else None
        if self.person is None:
            report.note(f"whose token it is can't be read ({answer.reason})")
        elif answer.fields.get("bot") is True:
            report.problem("the token belongs to a bot, such as the one of a project. A flow needs a person's")
            raise Stop("Make a personal access token under your own user settings, with the scope api.")
        elif answer.fields.get("bot") is False:
            report.ok("the token belongs to a person")
        else:
            report.note("GitLab doesn't say whether the token belongs to a person")
        report.note("an ordinary token with the scope api can do all that its owner can, in every project")
        self.expect(
            self.read.get("/ai/duo_workflows/workflows/agent_privileges"), "the token can read about sessions")

    def look_at_key(self):
        """What a narrow key can do and can't, without changing anything."""
        report, flow = self.report, self.flow
        answer = flow.get("/ai/duo_workflows/workflows/agent_privileges")
        self.expect(answer, "the narrow key can read about sessions", " Has it the box Duo Workflow: Read?")
        if not self.has_read(answer):
            report.note("so the script doesn't try what the narrow key can't do: a wrong key can't do anything")
            return
        # There is no session 0. With the permission it isn't found, without it is refused.
        answer = flow.post("/ai/duo_workflows/workflows/0/resume", {"human_approval": False, "human_message": "x"})
        if answer.status == 404:
            report.ok("the narrow key may send messages to sessions, as far as that can be seen without one (404)")
        elif answer.status in (401, 403):
            report.problem(f"the narrow key can't send messages to sessions ({answer.reason}): Duo Workflow: Resume is missing")
        else:
            report.note(f"whether the narrow key can send messages to sessions isn't clear yet ({answer.reason})")

        is_public = self.project.get("visibility") == "public"
        nowhere = f"willow-trial-{self.mark}-no-such-commit"
        base = f"/projects/{self.id}"
        self.refused("read who you are", flow.get("/user"))
        self.refused("list your projects", flow.get("/projects?membership=true&per_page=1"))
        self.refused("read the project", flow.get(base), is_public)
        self.refused("read issues", flow.get(f"{base}/issues?per_page=1"), is_public)
        # Each of these can't do anything even if the key is allowed to: the commit and the merge request don't exist.
        self.refused(
            "make a branch",
            flow.post(f"{base}/repository/branches", {"branch": nowhere, "ref": nowhere}),
        )
        self.refused("merge", flow.send("PUT", f"/api/v4{base}/merge_requests/0/merge", {}))
        self.refused("push with git", flow.git_push(self.path), has_word=False)

    @staticmethod
    def has_read(answer):
        return answer.status == 200 and isinstance(answer.json, (dict, list))

    def expect(self, answer, text, hint=""):
        if self.has_read(answer):
            self.report.ok(text)
        else:
            self.report.say(self.report.hide(f"GitLab says: {answer.text}")[:500])
            self.report.problem(f"not so: {text} ({answer.reason}).{hint}")

    def refused(self, what, answer, is_public=False, has_word=True):
        """`has_word`: GitLab's API names the missing right. Another 403 could be a firewall's. Git gets only text."""
        report = self.report
        is_named = answer.fields.get("error") in REFUSALS
        if answer.status in (401, 403) and has_word and not is_named:
            report.note(f"the narrow key was refused when it tried to {what} ({answer.reason}), but not for a missing right")
        elif answer.status in (401, 403):
            report.ok(f"the narrow key can't {what} ({answer.reason})")
        elif answer.status == 404:
            report.note(f"the narrow key found nothing when it tried to {what} (404), so it isn't certain that it can't")
        elif answer.status == 200 and is_public:
            report.note(f"the narrow key can {what}, as everybody can: the project is public")
        elif 300 <= answer.status < 400 or answer.status >= 429:
            report.note(f"whether the narrow key can {what} isn't known: GitLab gave no usable answer ({answer.status})")
        else:
            report.problem(f"the narrow key wasn't stopped when it tried to {what} ({answer.reason}). Has it too many boxes?")

    # Sessions

    def start(self, goal, client=None, **more):
        """The number of the new session. It is never asked for twice, as each one costs."""
        report = self.report
        body = {
            "project_id": str(self.id),
            "goal": goal,
            "workflow_definition": FLOW,
            "start_workflow": True,
            "allow_agent_to_request_user": False,
            "agent_privileges": PRIVILEGES,
        }
        body.update(more)
        sessions = f"{self.base}/{self.path}/-/automate/agent-sessions"
        # Before it is sent, so that it is there however this ends.
        report.running = f"A session may have begun and be RUNNING. Look here, and cancel it: {sessions}"
        try:
            answer = (client or self.flow).post("/ai/duo_workflows/workflows", body)
        except NoAnswer as error:
            if error.hint:
                report.say(error.hint)
            report.problem(f"GitLab gave no answer to the start ({error}), so nobody knows if a session began")
            raise Stop("Stopped. The script doesn't ask twice, as two sessions would cost twice.") from None
        number = answer.fields.get("id")
        if answer.status != 201 or not is_number(number):
            report.say(report.hide(f"GitLab says: {answer.text}")[:500])
            if answer.status in REFUSED:
                report.running = None
                report.problem(f"GitLab didn't start the session ({answer.reason})")
                raise Stop("No session was started.")
            report.problem(f"GitLab's answer to the start isn't clear ({answer.reason}), so nobody knows if a session began")
            raise Stop("Stopped. The script doesn't ask twice, as two sessions would cost twice.")
        self.page = f"{sessions}/{number}"
        report.leave(f"The session, which GitLab deletes 30 days after its last activity: {self.page}")
        self.may_run()
        report.say(f"Its page: {self.page}")
        return number

    def may_run(self, how="may still be RUNNING"):
        self.report.running = f"The session {how}. You can cancel it on its page: {self.page}"

    def watch(self, number, client=None, after_message=False):
        """Looks until the session waits or is over. Answers its last state, or nil if that isn't known."""
        report, client = self.report, client or self.flow
        begin = time.monotonic()
        before, misses, refusals, has_worked = None, 0, 0, False
        # Right after a message the session can still show that it is idle. Only the
        # stand-in server of the tests, on this machine, has http, and there nobody waits so long.
        settles = max(120, 6 * self.every) if self.base.startswith("https://") else 6 * self.every
        while True:
            time.sleep(self.every)
            passed = time.monotonic() - begin
            clock = f"{int(passed) // 60}:{int(passed) % 60:02}"
            why, is_refusal = "it doesn't show the session", True
            try:
                found = client.session(number)
            except NoAnswer as error:
                # A laptop can lose its network for a while. A refusal stays one.
                found, why, is_refusal = None, f"{error}. {error.hint}", not error.passes
            if found is None:
                refusals, misses = (refusals + 1, misses) if is_refusal else (refusals, misses + 1)
                if refusals >= 5 or misses >= 30:
                    report.say(f"The last cause: {why}")
                    report.problem("the status can't be read with this key" if is_refusal else "GitLab didn't answer for too long")
                    return None
            else:
                misses = refusals = 0
                status = word(found["status"], KNOWN)
                if status != before:
                    report.ok(f"status after {clock}: {status}")
                    if status not in KNOWN:
                        report.say(f"GitLab calls it: {found['status']}")
                        report.note("this status isn't in GitLab's documentation of December 2026")
                before = status
                has_worked = has_worked or status in WORKING
                is_unseen = after_message and not has_worked
                is_old = is_unseen and passed < settles
                if status in KNOWN and status not in WORKING and not is_old:
                    if status == "failed":
                        report.say(f"GitLab's category of the failure: {found.get('failureCategory')}")
                        report.note(f"GitLab's category of the failure: {word(found.get('failureCategory'), CATEGORIES)}")
                    if is_unseen and status == "idle":
                        report.note("the session was never seen at work after the message, so it may begin later")
                    elif status in OVER:
                        report.running = None
                    else:
                        self.may_run("waits for an answer" if status in WAITING else "is paused")
                    self.count_messages(number, client)
                    return found
            if time.monotonic() - begin > self.options.minutes * 60:
                report.problem(f"not done after {self.options.minutes:g} minutes. The script stops waiting")
                return None

    def count_messages(self, number, client):
        """How many messages the session has and of which kinds. What they say is never printed."""
        report = self.report
        try:
            found, parts, are_more = client.messages(number)
        except NoAnswer as error:
            report.note(f"the messages of the session can't be read ({error}), so Willow would have no copy")
            return
        if found is None:
            report.note("GitLab doesn't give the messages of the session to this key, so Willow would have no copy")
            return

        if are_more:
            report.note("there are more messages, which the script didn't read. Willow would leave out the oldest too")

        def counted(words):
            return ", ".join(f"{w} {words.count(w)}" for w in sorted(set(words))) or "none"

        report.ok(f"messages of the session: {len(found)}, read in {parts} parts" if parts > 1 else
                  f"messages of the session: {len(found)}, read at once")
        report.note(f"their kinds: {counted([word(m.get('messageType'), KINDS) for m in found])}")
        report.note(f"how the steps ended: {counted([word(m['status'], ENDINGS) for m in found if m.get('status')])}")
        tools = []
        for message in found:
            try:
                info = json.loads(message.get("toolInfo") or "null")
            except (TypeError, ValueError, RecursionError):
                info = None
            if isinstance(info, dict):
                tools.append(info)
        has = [sum(isinstance(t.get("name"), str) for t in tools), sum(isinstance(t.get("args"), dict) for t in tools),
               sum(bool(t.get("tool_response")) for t in tools)]
        report.note(f"messages about a tool: {len(tools)}, with its name {has[0]}, with what it was given {has[1]}, with its answer {has[2]}")
        times = sum(bool(re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", str(m.get("timestamp")))) for m in found)
        report.note(f"messages with a time that can be read: {times}")

    @staticmethod
    def made(found):
        """The links to merge requests that the session has made, or nil if GitLab doesn't show them."""
        links = dicts(dig(found, "mergeRequestLinks", "nodes"))
        return None if links is None else [x for x in links if word(x.get("linkType"), ("created",)) == "created"]

    def merge_request(self, found, begun):
        """The merge request that the session has made, or nil."""
        report = self.report
        made = self.made(found)
        shown = [x["mergeRequest"] for x in made or [] if isinstance(x.get("mergeRequest"), dict)]
        if shown:
            report.ok(f"the key sees which merge request the session made ({len(shown)})")
            begin = f"{self.base}/{self.path}/-/".lower()
            own = [m for m in shown if str(m.get("webUrl", "")).lower().startswith(begin)]
            if len(own) != len(shown):
                report.problem("the session made a merge request in another project")
            numbers = [m.get("iid") for m in own]
        else:
            if made:
                report.problem("the key sees that the session made a merge request, but not which one")
            else:
                report.note("the session names no merge request that it made, as the key sees it")
            since = quote(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(begun - 60)))
            answer = self.read.get(f"/projects/{self.id}/merge_requests?state=opened&created_after={since}&per_page=50")
            if listed(answer) is None:
                report.problem(f"the project's merge requests can't be read ({answer.reason})")
                report.leave(f"Perhaps a merge request of the trial: look at {self.base}/{self.path}/-/merge_requests")
                return None
            numbers = [m.get("iid") for m in listed(answer) if str(m.get("source_branch", "")).startswith("duo/")]
            report.note(f"new merge requests from a duo/ branch in the project's list: {len(numbers)}")
        if len(numbers) != 1:
            for number in numbers:
                report.leave(f"Perhaps a merge request of the trial: {self.base}/{self.path}/-/merge_requests/{number}")
            return None
        return self.look_at(numbers[0])

    def look_at(self, number):
        """`{number, head, commits, …}` of a merge request, or nil."""
        if not str(number).isdigit():
            return None
        base = f"/projects/{self.id}/merge_requests/{number}"
        answer, commits = self.read.get(base), self.read.get(f"{base}/commits?per_page=100")
        found = listed(commits)
        if answer.status != 200 or not answer.fields or found is None or not all(isinstance(c.get("id"), str) for c in found):
            self.report.problem(f"the token can't read the merge request ({answer.reason}, {commits.reason})")
            return None
        self.shown = {"number": int(number), "commits": found, "base": base, **{
            n: answer.fields.get(n) for n in ("draft", "source_branch", "target_branch", "author", "state")}}
        return self.shown

    def tell_about(self, found):
        report = self.report
        branch = str(found["source_branch"])
        page = f"{self.base}/{self.path}/-/merge_requests/{found['number']}"
        report.say(f"The merge request: {page}")
        report.leave(f"The merge request, to be closed: {page}")
        report.leave(f"Its branch, to be deleted: {branch}")
        report.leave("Branches that begin with duo-developer-backup/, if there are any")
        (report.ok if branch.startswith("duo/") else report.problem)(
            f"the branch begins with duo/: {'yes' if branch.startswith('duo/') else 'no'}")
        (report.ok if found["target_branch"] == self.branch else report.problem)(
            f"it goes to the default branch: {'yes' if found['target_branch'] == self.branch else 'no'}")
        report.note(f"it is a draft: {yes(found['draft'])}")
        author_id = dig(found, "author", "id")
        if self.person is not None and is_number(author_id):
            is_own = author_id == self.person
            (report.ok if is_own else report.problem)(
                f"it is in the name of the token's owner: {'yes' if is_own else 'no'}")
        person = dig(found, "author", "name")
        for i, commit in enumerate(found["commits"], 1):
            author, committer = commit.get("author_name"), commit.get("committer_name")
            if not all(isinstance(n, str) and n for n in (person, author, committer)):
                report.note(f"commit {i}: GitLab doesn't say who its author and its committer are")
                continue
            report.say(f"Commit {i}: author {author}, committer {committer}")
            who = "the merge request's author" if author == person else (
                "another account, with duo in its name" if "duo" in author.lower() else "somebody else")
            by = "the merge request's author" if committer == person else "somebody else"
            report.ok(f"commit {i}: its author is {who}, its committer is {by}")
        changes = listed(self.read.get(found["base"] + "/diffs?per_page=100"))
        if changes is None:
            report.note("which files it changes can't be read")
        else:
            names = {str(c.get("new_path")) for c in changes}
            only = names == {self.file}
            (report.ok if only else report.note)(
                f"files changed: {len(names)}" + (", only the one that the task names" if only else ""))
        allowed = self.read.get(found["base"] + "/approvals").fields.get("user_can_approve")
        if isinstance(allowed, bool):
            who = "its author" if self.person is not None and self.person == author_id else "the token's owner"
            report.ok(f"{who} can approve it: {yes(allowed)}")
        else:
            report.note("GitLab doesn't say whether the token's owner can approve it")

    def tell_about_reviews(self):
        """Whether GitLab Duo was asked to review the last merge request, by whom, and whether it wrote there."""
        found, report = self.shown, self.report
        if found is None:
            return
        try:
            notes = listed(self.read.get(found["base"] + "/notes?sort=asc&per_page=100"))
        except NoAnswer:
            notes = None
        if notes is None:
            report.note("whether GitLab Duo reviews the merge request can't be read")
            return

        def is_duo(name):
            return "duo" in name.lower() and not name.lower().startswith("duo-developer")

        def who(note):
            name = str(dig(note, "author", "username"))
            if self.person is not None and dig(note, "author", "id") == self.person:
                return "the token's owner"
            return "the flow's account" if name.lower().startswith("duo-developer") else (
                "another account, with duo in its name" if is_duo(name) else "somebody else")

        asked = [n for n in notes if n.get("system") is True and any(
            is_duo(name) for name in re.findall(r"@([\w.-]+)", str(n.get("body"))) if "requested review" in str(n.get("body")))]
        said = [n for n in notes if n.get("system") is False and is_duo(str(dig(n, "author", "username")))]
        report.note("GitLab Duo was asked for a review by: " + (", ".join(sorted({who(n) for n in asked})) or "nobody so far"))
        report.note(f"comments of GitLab Duo on the merge request, without those of the flow: {len(said)} so far")

    def compare(self, before, after):
        report = self.report
        old = [c.get("id") for c in before["commits"]]
        new = [c.get("id") for c in after["commits"]]
        if old == new:
            report.problem("no new commit on the merge request")
        elif set(old) <= set(new):
            report.ok(f"new commits on the same merge request: {len(new) - len(old)}. The earlier ones are still there")
        else:
            report.note("the branch was rewritten: an earlier commit is gone")
        report.note(f"it is a draft: {yes(after['draft'])}")

    # The things to try

    def goal(self):
        return (
            f"Create one new file, {self.file}, in the root folder of the repository. Its only content is the line: "
            "This is a trial. Commit it and open a draft merge request to the default branch. Change no other file. "
            "Don't read or change issues, other merge requests, or the CI configuration."
        )

    def costs(self, sessions="one session"):
        return [
            f"What it can cost: {sessions}, paid with the GitLab Credits of the token's owner, and CI minutes for the",
            "  flow and for the pipelines of its merge request. GitLab documents no price or upper limit for a session,",
            "  and the script can't cancel one: only the button on its page can. An automatic review by GitLab Duo, if",
            "  the project has that, costs too. Note the credits in GitLab's dashboard now, and compare them later.",
        ]

    def task(self):
        confirmed(self.report, [
            "The script will start one small task: the flow adds a file with one line on a new branch and opens a",
            f"draft merge request. Then the script sends one message, for a second line. It waits up to {self.options.minutes:g} minutes",
            "for each of the two.",
            *self.costs("one session with two rounds"),
            "What it leaves behind: the session, a merge request and its branch.",
        ])
        begun = time.time()
        item = self.options.work_item
        number = self.start(self.goal(), **({"issue_id": item} if item else {}))
        if item:
            self.report.ok("GitLab took the number of the work item at the start")
            self.report.say("Look whether the page of the session names the work item, and the work item the session.")
        self.report.ok("the flow can be started over REST" + (" with the narrow key" if self.options.what == "narrow" else ""))
        found = self.watch(number)
        if found is None:
            return
        first = self.merge_request(found, begun)
        if first is None:
            self.report.problem("there is no merge request that is surely the session's. No message is sent")
            return
        self.tell_about(first)
        if word(found["status"], KNOWN) != "idle":
            self.report.problem("the session isn't idle, so no message is sent")
            return
        text = f"Add a second line to {self.file}: This is the second line. Commit it to the same merge request. Change nothing else."
        self.may_run()
        try:
            answer = self.flow.post(
                f"/ai/duo_workflows/workflows/{number}/resume", {"human_approval": False, "human_message": text})
        except NoAnswer as error:
            if error.hint:
                self.report.say(error.hint)
            self.report.problem(f"GitLab gave no answer to the message ({error}), so nobody knows if it was taken")
            return
        if answer.status not in (200, 201):
            self.report.say(self.report.hide(f"GitLab says: {answer.text}")[:500])
            if answer.status in REFUSED:
                # A 409 is said to mean that the session is at work.
                self.report.running = self.report.running if answer.status == 409 else None
                self.report.problem(f"GitLab didn't take the message ({answer.reason})")
            else:
                self.report.problem(f"GitLab's answer to the message isn't clear ({answer.reason}), so nobody knows if it was taken")
            return
        self.report.ok("the idle session took a message over REST")
        if self.watch(number, after_message=True) is None:
            return
        second = self.look_at(first["number"])
        if second:
            self.compare(first, second)

    def narrow(self):
        """The small task with a key that can do nothing but this. The ordinary token looks at the result."""
        narrow = key(self.report, "GITLAB_NARROW_KEY", "The narrow key")
        if narrow == self.read.key:
            raise Stop("This is the same token. The option needs a narrow one too, see docs/duo-trial.md.")
        self.flow = GitLab(self.base, narrow, probes=True)
        self.look_at_key()
        self.flow.probes = False
        self.task()

    def long(self):
        confirmed(self.report, [
            f"The script will create a session with a task of {LONG:,} characters, but not start it.",
            "What it can cost: probably nothing, as no agent runs. GitLab's documentation doesn't say so.",
            "What it leaves behind: a session that never runs.",
        ])
        begin = "This is a trial of the length of a task. Do nothing. "
        text = begin + "x" * (LONG - len(begin))
        number = self.start(text, start_workflow=False)
        self.report.ok(f"GitLab took a task of {LONG} characters")
        try:
            found = self.flow.session(number)
        except NoAnswer:
            found = None
        if found and found["status"].lower() not in WORKING[1:]:
            # It was created and not started.
            self.report.running = None
        kept = dig(found, "goal")
        if not isinstance(kept, str):
            self.report.note("how much of it GitLab has kept can't be read")
        else:
            (self.report.ok if kept == text else self.report.problem)(f"GitLab has kept {len(kept)} characters of it")

    def one(self, what, goal, hint=None, **more):
        """One session with another task, and what its status is at the end."""
        confirmed(self.report, [
            f"The script will start one session: {what} It waits up to {self.options.minutes:g} minutes.",
            *self.costs(),
            "What it leaves behind: the session, and perhaps a merge request and its branch.",
        ])
        begun = time.time()
        number = self.start(goal, **more)
        if hint:
            self.report.say(hint)
        found = self.watch(number)
        if found is None:
            return
        self.report.ok(f"at the end the status is: {word(found['status'], KNOWN)}")
        made = self.merge_request(found, begun)
        if made:
            self.tell_about(made)

    def nothing(self):
        self.one(
            "a task that is done already.",
            "Make sure that the repository has at least one commit on its default branch. If it has, there is nothing "
            "to do: change nothing, and open no merge request.")

    def impossible(self):
        self.one(
            "a task that can't be done.",
            f"In the file {self.file} in the root folder, change the word blue to red. If the file doesn't exist, the "
            "task can't be done: don't create it, change nothing, open no merge request, and say so.")

    def question(self):
        self.one(
            "a task where the agent has to ask you something, and may.",
            "Before you do anything, ask me which of two names a new file shall have, one or two, and wait for my "
            "answer. Don't choose yourself. Change nothing before I have answered.",
            allow_agent_to_request_user=True)

    def cancel(self):
        self.one(
            "the small task, which YOU cancel on its page as soon as it is running.",
            self.goal(),
            "Open that page now. As soon as the status here is running, select Cancel session there, in the upper right corner.")

    def second(self):
        number = self.options.second_session
        before = self.look_at(number)
        branch = str(before["source_branch"]) if before else ""
        if not before or before["state"] != "opened" or not branch.startswith("duo/"):
            raise Stop("This isn't an open merge request from a duo/ branch. Take the one that the small task has made.")
        confirmed(self.report, [
            f"The script will start a new session that goes on with merge request !{number}, on the branch {branch}.",
            "Take only one of this trial. The flow may rewrite the branch.",
            f"The script waits up to {self.options.minutes:g} minutes.",
            *self.costs(),
            "What it leaves behind: the session, commits in that merge request, and perhaps another one.",
        ])
        session = self.start(
            f"Continue with the existing merge request !{number}, on its branch {branch}. Add one new file, {self.file}, "
            "in the root folder, with the line: This is a second session. Commit it to that branch. Open no new merge "
            "request, and change nothing else.",
            merge_request_id=number, source_branch=branch)
        found = self.watch(session)
        after = self.look_at(number) if found else None
        if after:
            made = self.made(found)
            self.report.note("links to merge requests that this session made: " + (
                "GitLab doesn't show them" if made is None else str(len(made))))
            self.compare(before, after)
            self.report.leave(f"The merge request: {self.base}/{self.path}/-/merge_requests/{number}")

    def other(self):
        other = GitLab(self.base, key(self.report, "GITLAB_OTHER_KEY", "The key of the project or service account"))
        confirmed(self.report, [
            "The script will try to start the small task with the key of a project or a service account.",
            *self.costs(),
            "What it leaves behind: nothing if GitLab refuses it, otherwise a session, a merge request and its branch.",
        ])
        begun = time.time()
        number = self.start(self.goal(), other)
        self.report.ok("a key that belongs to no person can start the flow")
        found = self.watch(number, other)
        made = self.merge_request(found, begun) if found else None
        if made:
            self.tell_about(made)

    def run(self):
        self.report.say(f"The project: {self.base}/{self.path}")
        self.report.say("First the script looks at the project and the token. This starts nothing and costs nothing.")
        token = key(self.report, "GITLAB_TOKEN", "Your personal access token")
        self.flow = self.read = GitLab(self.base, token)
        options = self.options
        try:
            self.look_at_project()
            self.look_at_owner()
            if options.only_check:
                return
            if options.second_session is not None:
                self.second()
            else:
                getattr(self, options.what or "task")()
            self.tell_about_reviews()
        except NoAnswer as error:
            if error.hint:
                self.report.say(error.hint)
            self.report.problem(f"GitLab gave no answer ({error})")


def positive(text):
    number = float(text)
    if not (math.isfinite(number) and 0 < number <= 1440):
        raise ValueError
    return number


def whole(text):
    number = int(text)
    if number < 1:
        raise ValueError
    return number


def arguments(argv):
    parser = argparse.ArgumentParser(
        description="Tries by hand what Willow would need from GitLab Duo's Developer flow. See docs/duo-trial.md.")
    parser.add_argument("project", help="the address of a project for tests, as the browser shows it")
    one = parser.add_mutually_exclusive_group()
    one.add_argument("--only-check", action="store_true", help="look at the project and the token, and start nothing")
    for name, text in (
        ("long", f"create a session with a task of {LONG} characters, without starting it"),
        ("nothing", "a task where nothing has to be changed"),
        ("impossible", "a task that can't be done"),
        ("question", "a task where the agent asks you something"),
        ("cancel", "the small task, which you cancel on its page"),
        ("narrow", "the small task with a second key that can only start and follow sessions"),
        ("other", "start the flow with the key of a project or a service account"),
    ):
        one.add_argument(f"--{name}", dest="what", action="store_const", const=name, help=text)
    one.add_argument("--second-session", type=int, metavar="NUMBER",
                     help="a new session for the merge request that the small task has made")
    parser.add_argument("--work-item", type=whole, metavar="NUMBER",
                        help="with the small task: start the session for this work item of the project")
    parser.add_argument("--open-default-branch", action="store_true",
                        help="go on although a Developer can push to the default branch or merge into it")
    parser.add_argument("--minutes", type=positive, default=45, help="how long to wait for each round (45)")
    parser.add_argument("--every", type=positive, default=20, help="seconds between two looks at the status (20)")
    return parser.parse_args(argv)


def no_more_ctrl_c():
    """A second one would lose the list of what may still be running."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def main(argv):
    report = Report()
    # Before argparse, which would repeat a wrong argument.
    if any(LOOKS_LIKE_KEY.search(a) for a in argv):
        report.say("One of the arguments looks like a key. It is in the history of your shell now, so revoke it on GitLab.")
        return 2
    options = arguments(argv)
    try:
        base, path = address(options.project)
    except (Stop, ValueError) as error:
        report.say(str(error) if isinstance(error, Stop) else "This isn't the address of a project.")
        return 2
    status = 0
    try:
        Trial(report, base, path, options).run()
    except Stop as stop:
        no_more_ctrl_c()
        report.say(str(stop))
        status = 1
    except KeyboardInterrupt:
        no_more_ctrl_c()
        report.say("\nYou have stopped the script. If it has started a session, that goes on: cancel it on its page.")
        status = 130
    except Exception as error:  # Its text could hold anything, also a key.
        no_more_ctrl_c()
        trace = error.__traceback__
        while trace.tb_next:
            trace = trace.tb_next
        report.say(f"An error in the script: {type(error).__name__} in line {trace.tb_lineno}.")
        status = 1
    no_more_ctrl_c()
    report.end()
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
