#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Reads what the documentation of GitHub and GitLab leaves open about merges, for the questions at the end of
docs/merging.md. It only reads, and it never prints the token.

    MY_KEY=... scripts/look_at_merge_settings.py gitlab group/project --key MY_KEY
    MY_KEY=... scripts/look_at_merge_settings.py gitlab group/project --key MY_KEY --merged 12
    MY_KEY=... scripts/look_at_merge_settings.py github owner/repository 7 --key MY_KEY

Use the token that Willow uses. `--key` is the name of the variable that has it. `--merged` is the number of a
merge request that Willow has merged. For GitHub give the number of an open pull request that lacks an approval
which a ruleset requires."""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

QUERY = """query($owner: String!, $name: String!, $number: Int!) { repository(owner: $owner, name: $name) {
  pullRequest(number: $number) { state reviewDecision mergeStateStatus viewerCanMergeAsAdmin } } }"""


class Problem(Exception):
    """Something to tell the person, without anything that the host has sent."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """The token goes to no other address."""

    def redirect_request(self, *_):
        return None


def ask(address, headers, body=None):
    """The answer as JSON, or None if there is no such thing."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(address, data=data, headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as answer:
            return json.loads(answer.read(5_000_000))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        why = {401: "it doesn't take the token", 403: "the token may not read this"}
        raise Problem(f"The host answered {error.code}: {why.get(error.code, 'it gave no answer that can be used')}.") from None
    except (OSError, ValueError):
        raise Problem("The host can't be reached, or its answer can't be read.") from None


def word(value):
    """A value from the host on one line, short and without control characters."""
    return re.sub(r"[^\w .,:/@+-]", "?", str(value))[:80]


def in_gitlab(args, key):
    api = f"{args.host}/api/v4/projects/{urllib.parse.quote(args.repository, safe='')}"
    headers = {"PRIVATE-TOKEN": key}
    project = ask(api, headers)
    if not isinstance(project, dict):
        raise Problem("There is no such project, or the token doesn't see it.")
    trains = project.get("merge_trains_enabled")
    print("Question 2, merge trains:")
    if "merge_trains_enabled" not in project:
        print("  GitLab doesn't name `merge_trains_enabled`. If the project has merge trains, take `merge` out of")
        print("  the permissions file and report it: Willow would merge past the train.")
    else:
        print(f"  GitLab says `merge_trains_enabled: {word(trains)}`. If that is what the project's settings show, all is right.")
    print(f"Merge method: {word(project.get('merge_method'))}. Squash: {word(project.get('squash_option'))}.")
    print("Question 3, the branch after a merge:")
    if args.merged is None:
        print("  Not looked at. Tick *Delete source branch* in a merge request, have Willow merge it without")
        print("  `deleteBranch`, and call this again with `--merged` and its number.")
        return
    request = ask(f"{api}/merge_requests/{args.merged}", headers)
    if not isinstance(request, dict) or request.get("state") != "merged":
        raise Problem("There is no such merge request, or it isn't merged.")
    ticked = request.get("force_remove_source_branch")
    branch = urllib.parse.quote(str(request.get("source_branch")), safe="")
    kept = ask(f"{api}/repository/branches/{branch}", headers) is not None
    print(f"  *Delete source branch* was {'ticked' if ticked is True else 'not ticked'}, and the branch is {'still there' if kept else 'gone'}.")
    if ticked is not True:
        print("  That doesn't answer the question: it is about one with the tick.")
    elif kept:
        print("  So GitLab goes by Willow's order.")
    else:
        print("  So GitLab goes by the tick, unless somebody has deleted the branch by hand.")


def in_github(args, key):
    owner, _, name = args.repository.partition("/")
    if args.number is None or not name or "/" in name:
        raise Problem("For GitHub give owner/repository and the number of an open pull request.")
    api = "https://api.github.com/graphql" if args.host is None else f"{args.host}/graphql"
    asked = {"query": QUERY, "variables": {"owner": owner, "name": name, "number": args.number}}
    answer = ask(api, {"Authorization": f"Bearer {key}"}, asked)
    try:
        found = answer["data"]["repository"]["pullRequest"]
        state, review, status, admin = (found[k] for k in ("state", "reviewDecision", "mergeStateStatus", "viewerCanMergeAsAdmin"))
    except (KeyError, TypeError):
        raise Problem("There is no such pull request, or the token doesn't see it.") from None
    print("Question 1, rules that the account may bypass:")
    print(f"  GitHub says `{word(status)}`; the review is `{word(review)}`; the account may pass the rules by: {word(admin)}.")
    if state != "OPEN" or review != "REVIEW_REQUIRED":
        print("  That doesn't answer the question: take an open pull request that lacks a required approval.")
    elif status == "BLOCKED":
        print("  So Willow doesn't merge past the rule with this token.")
    elif status in ("CLEAN", "UNSTABLE", "HAS_HOOKS"):
        print("  So Willow would merge past the rule with this token. Don't use this account for it.")
    else:
        print("  That doesn't answer the question: something else stands in the way. See to that first.")


def read(arguments):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("where", choices=("gitlab", "github"))
    parser.add_argument("repository")
    parser.add_argument("number", nargs="?", type=int)
    parser.add_argument("--key", required=True, help="the name of the variable with the token")
    parser.add_argument("--host", help="such as https://gitlab.example.com")
    parser.add_argument("--merged", type=int)
    args = parser.parse_args(arguments)
    if args.where == "gitlab" and args.host is None:
        args.host = "https://gitlab.com"
    if args.host is not None:
        args.host = args.host.rstrip("/")
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]+)?|http://127\.0\.0\.1:[0-9]+", args.host):
            parser.error("--host has to be an address such as https://gitlab.example.com")
    return args


def main(arguments):
    args = read(arguments)
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", args.key):
        # It may be the token itself.
        print("--key takes the name of a variable, not the token.", file=sys.stderr)
        return 2
    key = os.environ.get(args.key, "").strip()
    if not key or re.search(r"[^\x21-\x7e]", key):
        print("The variable that --key names has no token in it.", file=sys.stderr)
        return 2
    try:
        (in_gitlab if args.where == "gitlab" else in_github)(args, key)
    except Problem as problem:
        print(problem, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
