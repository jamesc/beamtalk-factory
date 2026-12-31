#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Runs scripts/look_at_merge_settings.py against a server that stands in for GitLab and GitHub. Needs no key
and no network."""

import http.server
import json
import os
import subprocess
import sys
import threading
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "look_at_merge_settings.py")
TOKEN = "glpat-planted-5521"
PROJECT = "/api/v4/projects/acme%2Fapp"


class Case(unittest.TestCase):
    def setUp(self):
        self.pages, self.seen = {}, []
        case = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def answer(self):
                size = int(self.headers.get("Content-Length") or 0)
                case.seen.append((self.command, self.path, self.rfile.read(size).decode()))
                code, body = case.pages.get(self.path, (404, {}))
                self.send_response(code)
                if code == 302:
                    self.send_header("Location", body)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            do_GET = do_POST = do_PUT = do_DELETE = answer

            def log_message(self, *_):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        # Whatever happened, nothing was written, and the token was not said.
        for method, _, body in self.seen:
            self.assertIn(method, ("GET", "POST"))
            self.assertNotIn("mutation", body)
            self.assertEqual(method == "POST", "query" in body)
        self.server.shutdown()
        self.server.server_close()

    def run_it(self, *words, key="KEY", token=TOKEN):
        environment = {"PATH": os.environ["PATH"], "KEY": token, "NO_PROXY": "*"}
        host = f"http://127.0.0.1:{self.server.server_address[1]}"
        done = subprocess.run([sys.executable, SCRIPT, *words, "--key", key, "--host", host],
                              env=environment, capture_output=True, text=True, timeout=30)
        self.assertNotIn(TOKEN, done.stdout + done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        return done.returncode, " ".join((done.stdout + done.stderr).split())

    def test_a_project_that_says_whether_it_has_trains(self):
        self.pages[PROJECT] = (200, {"merge_trains_enabled": True, "merge_method": "ff", "squash_option": "always"})
        code, text = self.run_it("gitlab", "acme/app")
        self.assertEqual(code, 0)
        self.assertIn("`merge_trains_enabled: True`", text)
        self.assertIn("Merge method: ff. Squash: always.", text)
        self.assertIn("Not looked at", text)

    def test_a_project_that_does_not(self):
        self.pages[PROJECT] = (200, {"merge_method": "merge"})
        self.assertIn("take `merge` out", self.run_it("gitlab", "acme/app")[1])

    def test_the_branch_after_a_merge(self):
        self.pages[PROJECT] = (200, {"merge_trains_enabled": False})
        for ticked, kept, says in ((True, True, "goes by Willow's order"), (True, False, "goes by the tick"),
                                   (False, False, "doesn't answer")):
            self.pages[PROJECT + "/merge_requests/12"] = (200, {
                "state": "merged", "force_remove_source_branch": ticked, "source_branch": "factory/a"})
            self.pages[PROJECT + "/repository/branches/factory%2Fa"] = (200 if kept else 404, {})
            self.assertIn(says, self.run_it("gitlab", "acme/app", "--merged", "12")[1])
        self.pages[PROJECT + "/merge_requests/12"] = (200, {"state": "opened"})
        self.assertEqual(self.run_it("gitlab", "acme/app", "--merged", "12")[0], 1)

    def test_a_rule_that_the_account_may_bypass(self):
        for status, says in (("BLOCKED", "doesn't merge past"), ("CLEAN", "would merge past"), ("BEHIND", "something else")):
            self.pages["/graphql"] = (200, {"data": {"repository": {"pullRequest": {
                "state": "OPEN", "reviewDecision": "REVIEW_REQUIRED", "mergeStateStatus": status,
                "viewerCanMergeAsAdmin": True}}}})
            self.assertIn(says, self.run_it("github", "acme/app", "7")[1])
        self.pages["/graphql"] = (200, {"errors": [{"message": "no"}]})
        self.assertEqual(self.run_it("github", "acme/app", "7")[0], 1)

    def test_what_goes_wrong(self):
        self.assertEqual(self.run_it("gitlab", "acme/app")[0], 1)
        self.pages[PROJECT] = (401, {"message": TOKEN})
        self.assertIn("doesn't take the token", self.run_it("gitlab", "acme/app")[1])
        self.pages[PROJECT] = (302, "/elsewhere")
        self.assertEqual(self.run_it("gitlab", "acme/app")[0], 1)
        self.assertNotIn("/elsewhere", [path for _, path, _ in self.seen])
        before = len(self.seen)
        self.assertEqual(self.run_it("gitlab", "acme/app", key=TOKEN)[0], 2)
        self.assertEqual(self.run_it("gitlab", "acme/app", token="")[0], 2)
        self.assertEqual(len(self.seen), before)


if __name__ == "__main__":
    unittest.main()
