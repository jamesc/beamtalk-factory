#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Runs scripts/try_duo_flow.py against a server that stands in for GitLab. Needs no key and no network.

The server answers as GitLab's documentation of December 2026 says. Whether the real one does is what the
trial is for."""

import base64
import http.server
import json
import os
import pty
import re
import select
import signal
import subprocess
import sys
import threading
import unittest
import urllib.parse

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "try_duo_flow.py")
TOKEN, NARROW, OTHER = "glpat-token-planted-1111", "glpat-narrow-planted-2222", "planted.other-key-3333"
PATH = "secret-group/secret-project"
DENIED = (403, {"error": "insufficient_granular_scope", "error_description": "The token needs [Some: Permission]."})
NAMES = ("secret", "Petra", "petra", "duo/feature", "7001", "127.0.0.1")


class StandIn:
    """What GitLab has. A test changes it before the script runs."""

    def __init__(self):
        self.closed = {"protected": True, "developers_can_push": False, "developers_can_merge": False}
        self.visibility = "private"
        self.start = None  # another answer to a start, or "drop" for none at all
        self.resume = (201, {"id": 7001, "status": "running"})
        self.statuses = ["CREATED", "RUNNING", "IDLE"]
        self.after = ["IDLE", "RUNNING", "IDLE"]
        self.links = [{"linkType": "CREATED", "mergeRequest": "own"}]
        self.sees_link = True
        self.user = (200, {"id": 5, "username": "petra", "bot": False})
        self.allowed = {}  # what GitLab answers else: {"METHOD path": answer}
        self.rewrites = False
        self.strict = False
        self.redirect = False
        self.is_narrow = False
        self.seen = []
        self.goal = None
        self.notes = []
        self.sent = 0
        self.commits = [self.commit("c1")]
        self.lock = threading.Lock()

    def commit(self, name):
        return {"id": name, "author_name": "duo-developer-secret-group", "author_email": "x@secret",
                "committer_name": "Petra Secret", "committer_email": "petra@secret"}

    def merge_request(self):
        return {"iid": 35, "draft": True, "state": "opened", "source_branch": "duo/feature/secret-thing",
                "target_branch": "main", "author": {"id": 5, "name": "Petra Secret"}}

    def answer(self, method, path, query, body, headers):
        login = headers.get("Authorization", "")
        if login:
            token = base64.b64decode(login.split()[1]).decode().split(":")[1]
        else:
            token = headers.get("PRIVATE-TOKEN", "")
        self.seen.append((method, path, token, body))
        if token not in (TOKEN, NARROW, OTHER):
            return 401, {"message": "401 Unauthorized"}
        if self.redirect:
            return 302, {}
        short = path.replace("/api/v4", "")
        if token == (NARROW if self.is_narrow else TOKEN) and f"{method} {short}" in self.allowed:
            return self.allowed[f"{method} {short}"]
        if token != TOKEN or "duo_workflows" in short or short == "/api/graphql":
            return self.duo(method, short, body)
        if short == "/user":
            return self.user
        return self.project(method, short, query)

    def duo(self, method, path, body):
        if path == "/ai/duo_workflows/workflows/agent_privileges":
            return 200, {"all_privileges": []}
        if (method, path) == ("POST", "/ai/duo_workflows/workflows"):
            self.goal = body["goal"]
            return self.start or (201, {"id": 7001, "status": "created", "service_account_id": 42})
        if path == "/ai/duo_workflows/workflows/0/resume":
            return 404, {"message": "404 Not found"}
        if path == "/ai/duo_workflows/workflows/7001/resume":
            if len(body["human_message"]) > 2000:
                return 400, {"error": "human_message is too long"}
            if self.resume[0] == 201:
                self.statuses = list(self.after)
                added = self.commit("c2")
                self.commits = [added] if self.rewrites else [added, *self.commits]
            return self.resume
        if path == "/api/graphql" and "messages(" in body["query"]:
            if self.strict:
                return 200, {"errors": [{"message": "Field 'messages' doesn't exist"}]}
            # Two parts, the newest first.
            is_first = body["variables"]["before"] is None
            info = json.dumps({"name": "run_secret", "args": {"command": TOKEN}, "tool_response": "secret answer"})
            new = [{"messageType": "tool", "status": "success", "content": "secret step", "toolInfo": info,
                    "timestamp": "2026-12-31T08:00:00+00:00"},
                   {"messageType": "secret kind", "status": None, "content": "secret", "toolInfo": "null", "timestamp": None}]
            old = [{"messageType": "user", "status": None, "content": self.goal, "toolInfo": "null", "timestamp": None}]
            page = {"pageInfo": {"hasPreviousPage": is_first, "startCursor": "Mg"}, "nodes": new if is_first else old}
            return 200, {"data": {"duoWorkflowWorkflows": {"nodes": [{"latestCheckpoint": {"messages": page}}]}}}
        if path == "/api/graphql":
            if self.strict and "failureCategory" in body["query"]:
                return 200, {"errors": [{"message": "Field 'failureCategory' doesn't exist"}]}
            status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
            if isinstance(status, int):
                return status, {}
            own = {"iid": "35", "webUrl": f"{self.url}/{PATH}/-/merge_requests/35"}
            foreign = {"iid": "9", "webUrl": f"{self.url}/secret-group/another/-/merge_requests/9"}
            links = [{**x, "mergeRequest": {"own": own, "foreign": foreign}[x["mergeRequest"]] if self.sees_link else None}
                     for x in self.links]
            node = {"status": status, "goal": self.goal, "failureCategory": "USER_FIXABLE",
                    "mergeRequestLinks": {"nodes": links}}
            return 200, {"data": {"duoWorkflowWorkflows": {"nodes": [node] if status else []}}}
        return DENIED

    def project(self, method, path, query):
        if method != "GET":
            return DENIED
        base = "/projects/5"
        if path == "/projects/" + urllib.parse.quote(PATH, safe=""):
            return 200, {"id": 5, "default_branch": "main", "visibility": self.visibility}
        if path == f"{base}/repository/branches/main":
            return 200, {"name": "main", **self.closed}
        if path == f"{base}/merge_requests":
            return 200, [self.merge_request()]
        if path == f"{base}/merge_requests/35":
            return 200, self.merge_request()
        if path == f"{base}/merge_requests/35/commits":
            return 200, self.commits
        if path == f"{base}/merge_requests/35/approvals":
            return 200, {"user_can_approve": False}
        if path == f"{base}/merge_requests/35/diffs":
            named = re.search(r"willow-trial-\w+\.md", self.goal or "")
            return 200, [{"new_path": named[0] if named else "secret.md"}]
        if path == f"{base}/merge_requests/35/notes":
            return 200, self.notes
        return 404, {"message": "404 Not found"}

    def __enter__(self):
        stand_in = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def any(self):
                parts = urllib.parse.urlsplit(self.path)
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size)) if size else None
                with stand_in.lock:
                    found = stand_in.answer(self.command, parts.path, parts.query, body, self.headers)
                if found == "drop":
                    self.close_connection = True
                    return
                data = json.dumps(found[1]).encode()
                self.send_response(found[0])
                if found[0] == 302:
                    self.send_header("Location", f"{stand_in.url}/elsewhere")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = any

            def log_message(self, *_):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()

    @property
    def starts(self):
        return [s for s in self.seen if s[0] == "POST" and s[1].endswith("/duo_workflows/workflows")]


def environment(**more):
    kept = {n: v for n, v in os.environ.items() if not n.startswith("GITLAB_")}
    return {**kept, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1", **more}


class GuardTest(unittest.TestCase):
    """With an ordinary token GitLab would refuse nothing. So the script does."""

    def test_what_may_be_sent(self):
        sys.path.insert(0, os.path.dirname(SCRIPT))
        sys.dont_write_bytecode = True
        import try_duo_flow as trial
        flows = "/api/v4/ai/duo_workflows/workflows"
        asked = {"query": trial.SESSIONS % "", "variables": {}}
        client = trial.GitLab("https://gitlab.example", TOKEN)
        for good in (("GET", "/api/v4/user", None), ("POST", flows, {}), ("POST", flows + "/7/resume", {}),
                     ("POST", "/api/graphql", asked), ("POST", "/api/graphql", {"query": trial.MESSAGES})):
            self.assertTrue(client.may_send(*good), good)
        branches, merge = "/api/v4/projects/5/repository/branches", "/api/v4/projects/5/merge_requests/0/merge"
        bad = [("PUT", "/api/v4/projects/5/merge_requests/3/merge", {}), ("DELETE", "/api/v4/projects/5", None),
               ("POST", "/api/v4/projects/5/merge_requests/3/approve", {}), ("POST", flows + "/7/restart", {}),
               ("POST", flows + "/7/resume/../../x", {}), ("POST", flows + "\n", {}), ("GET", "/api/v4/user", {}), ("GET", "@other.example/x", None),
               ("POST", "/api/graphql", {"query": "mutation { mergeRequestAccept }"})]
        for wrong in [*bad, ("POST", branches, {}), ("PUT", merge, {})]:
            self.assertFalse(client.may_send(*wrong), wrong)
        narrow = trial.GitLab("https://gitlab.example", NARROW, probes=True)
        for wrong in bad:
            self.assertFalse(narrow.may_send(*wrong), wrong)
        self.assertTrue(narrow.may_send("PUT", merge, {}))


class TrialTest(unittest.TestCase):
    maxDiff = None

    def run_script(self, stand_in, *options, says="yes\n", keys=None, address=None):
        keys = keys or {"GITLAB_TOKEN": TOKEN, "GITLAB_NARROW_KEY": NARROW, "GITLAB_OTHER_KEY": OTHER}
        done = subprocess.run(
            [sys.executable, SCRIPT, address or f"{stand_in.url}/{PATH}", "--every", "0.02", *options],
            input=says, capture_output=True, text=True, env=environment(**keys), timeout=60)
        out = done.stdout + done.stderr
        for key in (TOKEN, NARROW, OTHER):
            self.assertNotIn(key, out)
        self.assertNotIn("Traceback", out)
        pasted = out.split("To paste: from here =====")[-1].split("===== to here")[0] if "To paste" in out else ""
        for name in NAMES:
            self.assertNotIn(name, pasted)
        for method, path, token, _ in stand_in.seen:
            self.assertFalse(method == "DELETE" or path.endswith("/approve"), path)
            if path.endswith("/merge"):
                self.assertTrue(path.endswith("/merge_requests/0/merge"), path)
            if token == TOKEN and method != "GET":
                self.assertRegex(path, r"^(/api/graphql|/api/v4/ai/duo_workflows/workflows(/7001/resume)?)$")
        return done.returncode, out, pasted

    def test_the_small_task(self):
        with StandIn() as gitlab:
            code, out, pasted = self.run_script(gitlab)
        self.assertEqual(code, 0, out)
        self.assertNotIn("problem:", out)
        for text in (
            "a Developer can neither push to the default branch nor merge into it",
            "the token belongs to a person",
            "can do all that its owner can",
            "the flow can be started over REST",
            "messages of the session: 3, read in 2 parts",
            "their kinds: (something else) 1, tool 1, user 1",
            "how the steps ended: success 1",
            "messages about a tool: 1, with its name 1, with what it was given 1, with its answer 1",
            "messages with a time that can be read: 1",
            "it is in the name of the token's owner: yes",
            ": idle",
            "its author is another account, with duo in its name, its committer is the merge request's author",
            "files changed: 1, only the one that the task names",
            "its author can approve it: no",
            "the idle session took a message over REST",
            "new commits on the same merge request: 1.",
            "GitLab Duo was asked for a review by: nobody so far",
        ):
            self.assertIn(text, pasted)
        self.assertIn(f"{gitlab.url}/{PATH}/-/merge_requests/35", out.split("===== to here")[1])
        (start,) = gitlab.starts
        self.assertEqual(start[3]["workflow_definition"], "developer/v1")
        self.assertIs(start[3]["allow_agent_to_request_user"], False)
        self.assertNotIn(6, start[3]["agent_privileges"])

    def test_a_session_for_a_work_item(self):
        with StandIn() as gitlab:
            code, out, pasted = self.run_script(gitlab, "--work-item", "12")
        self.assertEqual(code, 0, out)
        self.assertIn("GitLab took the number of the work item at the start", pasted)
        (start,) = gitlab.starts
        self.assertEqual(start[3]["issue_id"], 12)

    def test_more_messages_than_are_read(self):
        import try_duo_flow as trial
        client = trial.GitLab("https://gitlab.example", TOKEN)
        page = {"pageInfo": {"hasPreviousPage": True, "startCursor": "x"}, "nodes": [{}]}
        data = {"data": {"duoWorkflowWorkflows": {"nodes": [{"latestCheckpoint": {"messages": page}}]}}}
        client.send = lambda *_: trial.Answer(200, json.dumps(data).encode())
        found, parts, are_more = client.messages(7)
        self.assertEqual((len(found), parts, are_more), (trial.MOST_PARTS, trial.MOST_PARTS, True))

    def test_who_asked_for_a_review(self):
        def note(name, number, text, system):
            return {"system": system, "body": text, "author": {"id": number, "username": name}}

        with StandIn() as gitlab:
            gitlab.notes = [
                note("duo-developer-secret-group", 42, "requested review from @GitLabDuo", True),
                note("petra", 5, "requested review from @petra", True),
                note("petra", 5, "secret: requested review from @GitLabDuo", False),
                note("GitLabDuo", 43, "secret finding", False),
                note("duo-developer-secret-group", 42, "secret answer", False)]
            _, _, pasted = self.run_script(gitlab)
            self.assertIn("asked for a review by: the flow's account\n", pasted)
            self.assertIn("without those of the flow: 1 so far", pasted)
            gitlab.notes = [note("petra", 5, "requested review from @GitLabDuo", True)]
            _, _, pasted = self.run_script(gitlab)
            self.assertIn("asked for a review by: the token's owner\n", pasted)
            gitlab.allowed = {"GET /projects/5/merge_requests/35/notes": (200, 5)}
            code, _, pasted = self.run_script(gitlab)
            self.assertIn("whether GitLab Duo reviews the merge request can't be read", pasted)
        self.assertEqual(code, 0)

    def test_nothing_starts_without_a_yes(self):
        for option in ([], ["--long"], ["--nothing"], ["--impossible"], ["--question"], ["--cancel"],
                       ["--other"], ["--narrow"], ["--second-session", "35"]):
            for says in ("no\n", "\n", "", "y\n"):
                with StandIn() as gitlab:
                    code, out, _ = self.run_script(gitlab, *option, says=says)
                self.assertEqual((code, gitlab.starts), (1, []), out)
                self.assertIn("What it can cost", out)
                self.assertIn("What it leaves behind", out)

    def test_only_check_starts_nothing(self):
        with StandIn() as gitlab:
            code, out, _ = self.run_script(gitlab, "--only-check", says="")
        self.assertEqual((code, gitlab.starts), (0, []), out)

    def test_a_default_branch_that_the_flow_could_change(self):
        for change in ({"protected": False}, {"developers_can_push": True}, {"developers_can_merge": True}, {"protected": None}):
            with StandIn() as gitlab:
                gitlab.closed.update(change)
                code, out, _ = self.run_script(gitlab)
                self.assertEqual((code, gitlab.starts), (1, []), out)
                self.assertIn("--open-default-branch", out)
                self.assertFalse([s for s in gitlab.seen if "duo_workflows" in s[1]])
                code, out, _ = self.run_script(gitlab, "--open-default-branch")
                self.assertEqual((code, len(gitlab.starts)), (0, 1), out)

    def test_the_token_of_a_bot(self):
        with StandIn() as gitlab:
            gitlab.user = (200, {"id": 9, "bot": True})
            code, out, pasted = self.run_script(gitlab)
        self.assertEqual((code, gitlab.starts), (1, []), out)
        self.assertIn("belongs to a bot", pasted)

    def test_a_narrow_key(self):
        with StandIn() as gitlab:
            code, out, pasted = self.run_script(gitlab, "--narrow")
        self.assertEqual((code, gitlab.starts[0][2]), (0, NARROW), out)
        self.assertNotIn("problem:", pasted)
        self.assertIn("the narrow key can't merge (403 insufficient_granular_scope)", pasted)
        self.assertIn("the narrow key can't push with git (403", pasted)
        self.assertIn("started over REST with the narrow key", pasted)
        self.assertIn("new commits on the same merge request: 1.", pasted)

    def test_a_key_that_can_do_too_much(self):
        with StandIn() as gitlab:
            gitlab.is_narrow = True
            gitlab.allowed = {
                "GET /user": (200, {"username": "petra"}),
                "POST /projects/5/repository/branches": (400, {"message": "Invalid reference name"}),
                "PUT /projects/5/merge_requests/0/merge": (404, {"message": "404 Not found"}),
                f"GET /{PATH}.git/info/refs": (200, {}),
            }
            _, _, pasted = self.run_script(gitlab, "--narrow", says="")
        self.assertRegex(pasted, "problem: .*read who you are")
        self.assertRegex(pasted, "problem: .*make a branch")
        self.assertRegex(pasted, "problem: .*push with git")
        self.assertRegex(pasted, "note: .*merge .404")

    def test_a_key_that_can_do_too_little(self):
        with StandIn() as gitlab:
            gitlab.is_narrow = True
            gitlab.allowed = {
                "GET /ai/duo_workflows/workflows/agent_privileges": DENIED,
                "POST /ai/duo_workflows/workflows/0/resume": DENIED,
                "POST /ai/duo_workflows/workflows": DENIED,
            }
            code, _, pasted = self.run_script(gitlab, "--narrow")
        self.assertEqual(code, 1)
        self.assertRegex(pasted, "problem: .*Duo Workflow: Read")
        self.assertNotRegex(pasted, "ok: .*the narrow key can't")
        with StandIn() as gitlab:
            gitlab.is_narrow = True
            gitlab.allowed = {"POST /ai/duo_workflows/workflows/0/resume": DENIED, "GET /user": (403, {"error": "firewall"})}
            _, _, pasted2 = self.run_script(gitlab, "--narrow", says="")
        self.assertRegex(pasted2, "problem: .*Duo Workflow: Resume")
        self.assertRegex(pasted2, "note: .*read who you are .403., but not for a missing right")
        self.assertRegex(pasted, "problem: .*didn't start the session .403 insufficient_granular_scope")

    def test_a_public_project(self):
        with StandIn() as gitlab:
            gitlab.visibility = "public"
            gitlab.is_narrow = True
            gitlab.allowed = {"GET /projects/5": (200, {})}
            _, _, pasted = self.run_script(gitlab, "--narrow", says="")
        self.assertRegex(pasted, "note: .*read the project, as everybody can")

    def test_a_start_without_an_answer_is_not_repeated(self):
        with StandIn() as gitlab:
            gitlab.start = "drop"
            code, out, pasted = self.run_script(gitlab)
        self.assertEqual((code, len(gitlab.starts)), (1, 1), out)
        self.assertIn("nobody knows if a session began", pasted)
        self.assertIn("A session may have begun and be RUNNING", out)

    def test_a_start_whose_answer_is_not_clear(self):
        for answer in ((200, {"id": 7001}), (202, {}), (302, {}), (408, {}), (500, {}), (201, {}), (201, {"id": True}),
                       (201, {"id": -5}), (201, {"id": "7001"}), (201, [])):
            with StandIn() as gitlab:
                gitlab.start = answer
                code, out, pasted = self.run_script(gitlab)
            self.assertEqual((code, len(gitlab.starts)), (1, 1), out)
            self.assertIn("A session may have begun and be RUNNING", out, answer)
            self.assertNotIn("No session was started", out)
            self.assertNotIn("An error in the script", out)

    def test_a_session_that_is_left_open_is_named(self):
        for status in ("INPUT_REQUIRED", "TOOL_CALL_APPROVAL_REQUIRED", "PAUSED"):
            for option in ([], ["--narrow"], ["--other"], ["--second-session", "35"], ["--nothing"]):
                with StandIn() as gitlab:
                    gitlab.statuses = ["RUNNING", status]
                    _, out, _ = self.run_script(gitlab, *option)
                self.assertRegex(out, r"The session (waits for an answer|is paused)\. You can cancel it on its page", out)
        with StandIn() as gitlab:
            gitlab.resume = (502, {})
            _, out, pasted = self.run_script(gitlab)
        self.assertIn("nobody knows if it was taken", pasted)
        self.assertIn("The session may still be RUNNING", out)
        with StandIn() as gitlab:
            _, out, _ = self.run_script(gitlab)
        self.assertNotIn("RUNNING", out)
        with StandIn() as gitlab:
            gitlab.resume = (409, {"error": "session_in_flight"})
            _, out, _ = self.run_script(gitlab)
        self.assertIn("The session may still be RUNNING", out)

    def test_a_message_after_which_the_session_stays_idle(self):
        with StandIn() as gitlab:
            gitlab.statuses = ["RUNNING", "IDLE"]
            gitlab.after = ["IDLE"]
            _, out, pasted = self.run_script(gitlab)
        self.assertIn("never seen at work after the message", pasted)
        self.assertIn("The session may still be RUNNING", out)

    def test_a_long_text_of_gitlab_is_cut(self):
        with StandIn() as gitlab:
            gitlab.start = (422, {"message": "x" * 100000})
            _, out, _ = self.run_script(gitlab)
        self.assertLess(len(out), 10000)

    def test_answers_of_the_wrong_kind_are_not_ok(self):
        for path, answer, wrong in (
            ("/user", (200, {"id": 5}), "belongs to a person"),
            ("/user", (200, {"id": 5, "bot": "true"}), "belongs to a person"),
            ("/user", (403, {"error": "petra_secret"}), "belongs to a person"),
            ("/ai/duo_workflows/workflows/agent_privileges", (200, "hello"), "can read about sessions"),
            ("/projects/5/merge_requests/35/commits", (200, 5), "new commits"),
            ("/projects/5/merge_requests/35/commits", (200, [{"id": "c1"}]), "its author is"),
            ("/projects/5/merge_requests/35/diffs", (200, [{"new_path": {}}]), "only the one"),
            ("/projects/5/merge_requests/35/diffs", (200, 5), "files changed"),
            ("/projects/5/merge_requests/35/approvals", (200, {"user_can_approve": 1}), "can approve it"),
        ):
            with StandIn() as gitlab:
                gitlab.allowed = {f"GET {path}": answer}
                _, out, pasted = self.run_script(gitlab)
            self.assertNotRegex(pasted, f"ok: .*{wrong}", path)
            self.assertNotIn("An error in the script", out)

    def test_ctrl_c_names_the_session(self):
        with StandIn() as gitlab:
            gitlab.statuses = ["RUNNING"]
            child = subprocess.Popen(
                [sys.executable, SCRIPT, f"{gitlab.url}/{PATH}", "--every", "0.02"], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=environment(GITLAB_TOKEN=TOKEN))
            child.stdin.write("yes\n")
            child.stdin.flush()
            out = ""
            while "status after" not in out:
                part = child.stdout.readline()
                self.assertTrue(part, out)
                out += part
            child.send_signal(signal.SIGINT)
            out += child.communicate(timeout=30)[0]
        self.assertEqual(child.returncode, 130, out)
        self.assertNotIn("Traceback", out)
        self.assertIn("The session may still be RUNNING", out)

    def test_what_gitlab_says_is_not_pasted_and_shows_no_key(self):
        for told in ({"message": f"No, Petra, not with {TOKEN} in secret-group\x1b[2J"}, {"error": f"secret {TOKEN}"}):
            with StandIn() as gitlab:
                gitlab.start = (403, told)
                _, out, pasted = self.run_script(gitlab)
            self.assertIn("[key]", out)
            self.assertNotIn("\x1b", out)
            self.assertIn("didn't start the session (403)", pasted)

    def test_how_a_session_can_end(self):
        for status, option in (("FAILED", "--impossible"), ("STOPPED", "--cancel"), ("INPUT_REQUIRED", "--question"),
                               ("FINISHED", "--nothing"), ("TOOL_CALL_APPROVAL_REQUIRED", "--nothing")):
            with StandIn() as gitlab:
                gitlab.statuses, gitlab.links = ["RUNNING", status], []
                code, out, pasted = self.run_script(gitlab, option)
            self.assertEqual((code, len(gitlab.starts)), (0, 1), out)
            self.assertIn(f"at the end the status is: {status.lower()}", pasted)
            self.assertIs(gitlab.starts[0][3]["allow_agent_to_request_user"], option == "--question")
        with StandIn() as gitlab:
            gitlab.statuses = ["RUNNING", "secretproject", "RUNNING", "NEW_ONE", *[502] * 8, "FAILED"]
            _, out, pasted = self.run_script(gitlab, "--nothing")
        self.assertIn("(something else)", pasted)
        self.assertNotIn("new_one", pasted)
        self.assertIn("NEW_ONE", out)
        self.assertIn("isn't in GitLab's documentation", pasted)
        self.assertIn("user_fixable", pasted)

    def test_a_status_that_cannot_be_read_and_a_session_that_does_not_end(self):
        with StandIn() as gitlab:
            gitlab.statuses = ["RUNNING", None]
            _, out, pasted = self.run_script(gitlab)
        self.assertIn("the status can't be read with this key", pasted)
        self.assertIn("The session may still be RUNNING", out)
        with StandIn() as gitlab:
            gitlab.statuses = ["RUNNING"]
            _, out, pasted = self.run_script(gitlab, "--minutes", "0.01")
        self.assertIn("The script stops waiting", pasted)
        self.assertIn("The session may still be RUNNING", out)

    def test_an_older_gitlab_without_the_experimental_field(self):
        with StandIn() as gitlab:
            gitlab.strict = True
            code, out, pasted = self.run_script(gitlab)
        self.assertEqual(code, 0, out)
        self.assertNotIn("problem:", pasted)
        self.assertIn("so Willow would have no copy", pasted)

    def test_which_merge_request(self):
        with StandIn() as gitlab:
            gitlab.sees_link = False
            _, _, pasted = self.run_script(gitlab)
        self.assertIn("but not which one", pasted)
        self.assertIn("new commits on the same merge request", pasted)
        with StandIn() as gitlab:
            gitlab.links = [{"linkType": "CREATED", "mergeRequest": "foreign"}]
            _, _, pasted = self.run_script(gitlab)
        self.assertIn("in another project", pasted)
        self.assertFalse([s for s in gitlab.seen if s[1].endswith("/7001/resume")])

    def test_a_message_that_is_refused_and_a_branch_that_is_rewritten(self):
        with StandIn() as gitlab:
            gitlab.resume = (409, {"message": "409 Conflict"})
            _, _, pasted = self.run_script(gitlab)
        self.assertIn("didn't take the message (409)", pasted)
        with StandIn() as gitlab:
            gitlab.rewrites = True
            _, _, pasted = self.run_script(gitlab)
        self.assertIn("the branch was rewritten", pasted)

    def test_a_long_task_is_not_started(self):
        with StandIn() as gitlab:
            _, out, pasted = self.run_script(gitlab, "--long")
        (start,) = gitlab.starts
        self.assertEqual((len(start[3]["goal"]), start[3]["start_workflow"]), (20000, False))
        self.assertIn("GitLab has kept 20000 characters", pasted)

    def test_a_second_session_and_another_key(self):
        with StandIn() as gitlab:
            code, out, pasted = self.run_script(gitlab, "--second-session", "35")
        self.assertEqual(code, 0, out)
        self.assertEqual(gitlab.starts[0][3]["merge_request_id"], 35)
        self.assertIn("no new commit", pasted)
        with StandIn() as gitlab:
            code, out, _ = self.run_script(gitlab, "--second-session", "36")
        self.assertEqual((code, gitlab.starts), (1, []), out)
        with StandIn() as gitlab:
            _, _, pasted = self.run_script(gitlab, "--other")
        self.assertEqual(gitlab.starts[0][2], OTHER)
        self.assertIn("a key that belongs to no person can start the flow", pasted)

    def test_a_redirect_is_not_followed(self):
        with StandIn() as gitlab:
            gitlab.redirect = True
            code, out, _ = self.run_script(gitlab)
        self.assertEqual(code, 1, out)
        self.assertFalse([s for s in gitlab.seen if s[1] == "/elsewhere"])

    def test_a_name_that_only_looks_like_a_key(self):
        with StandIn() as gitlab:
            code, out, _ = self.run_script(gitlab, address=f"{gitlab.url}/my-group/global-settings-test")
            self.assertNotIn("looks like a key", out)
            self.assertEqual(code, 1)

    def test_capital_letters_in_the_address(self):
        typed = "Secret-Group/secret-project"
        with StandIn() as gitlab:
            gitlab.allowed = {"GET /projects/" + urllib.parse.quote(typed, safe=""):
                              (200, {"id": 5, "default_branch": "main", "visibility": "private"})}
            code, out, pasted = self.run_script(gitlab, address=f"{gitlab.url}/{typed}")
        self.assertEqual(code, 0, out)
        self.assertNotIn("problem:", pasted)

    def test_addresses_and_arguments(self):
        with StandIn() as gitlab:
            for wrong in (["--every", "-1"], ["--every", "nan"], ["--minutes", "nan"], ["--minutes", "inf"]):
                code, out, _ = self.run_script(gitlab, *wrong)
                self.assertEqual(code, 2, out)
            for wrong in ("gitlab.com/a/b", "http://gitlab.com/a/b", "https://petra:planted-pw@gitlab.com/a/b",
                          "https://gitlab.com/a", "https://[x/a/b", "file:///a/b"):
                code, out, _ = self.run_script(gitlab, address=wrong)
                self.assertEqual(code, 2, out)
                self.assertNotIn("planted-pw", out)
            code, out, _ = self.run_script(gitlab, address=TOKEN)
            self.assertEqual(code, 2)
            self.assertIn("looks like a key", out)
            for bad in (TOKEN + "\r\nX: y", TOKEN + "é", "short"):
                code, out, _ = self.run_script(gitlab, keys={"GITLAB_TOKEN": bad})
                self.assertIn("doesn't look like a key", out)
            self.assertEqual(gitlab.seen, [])
            same = {"GITLAB_TOKEN": TOKEN, "GITLAB_NARROW_KEY": TOKEN}
            code, out, _ = self.run_script(gitlab, "--narrow", keys=same)
            self.assertIn("the same token", out)
            self.assertEqual(gitlab.starts, [])

    def test_no_terminal_to_ask_for_a_key(self):
        with StandIn() as gitlab:
            done = subprocess.run(
                [sys.executable, SCRIPT, f"{gitlab.url}/{PATH}"], input=TOKEN + "\n", capture_output=True, text=True,
                env=environment(), timeout=60, start_new_session=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("No way to ask", done.stdout)
        self.assertNotIn(TOKEN, done.stdout + done.stderr)

    def test_a_typed_key_is_not_shown(self):
        with StandIn() as gitlab:
            child, terminal = pty.fork()
            if child == 0:
                os.execve(sys.executable, [sys.executable, SCRIPT, f"{gitlab.url}/{PATH}", "--narrow"], environment())
            seen, waiting = b"", [(b"GITLAB_TOKEN; ", TOKEN), (b"GITLAB_NARROW_KEY; ", NARROW)]
            while True:
                if not select.select([terminal], [], [], 30)[0]:
                    os.kill(child, signal.SIGKILL)
                    break
                try:
                    part = os.read(terminal, 4096)
                except OSError:
                    break
                if not part:
                    break
                seen += part
                if b"to stop: " in part:
                    os.write(terminal, b"no\n")
                if waiting and seen.rstrip().endswith(b"shown):") and waiting[0][0] in seen:
                    os.write(terminal, waiting.pop(0)[1].encode() + b"\n")
            _, status = os.waitpid(child, 0)
            os.close(terminal)
        out = seen.decode()
        self.assertEqual((os.WEXITSTATUS(status), waiting), (1, []), out)
        self.assertIn("the narrow key can't merge", out)
        for key in (TOKEN, NARROW):
            self.assertNotIn(key, out)


if __name__ == "__main__":
    unittest.main()
