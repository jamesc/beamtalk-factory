#!/usr/bin/env python3
"""A stand-in for `duo acp`: it speaks as much of the protocol as `DuoBackend` needs, and has no model.

The file `does` in HOME says what is wrong, if anything. What it was started
with is appended to `started` there."""
import json, os, sys

HOME = os.environ["HOME"]
DOES = open(HOME + "/does").read().strip() if os.path.exists(HOME + "/does") else ""
with open(HOME + "/started", "a") as f:
    f.write(json.dumps({"args": sys.argv[1:], "names": sorted(os.environ)}) + "\n")


def send(**message):
    print(json.dumps({"jsonrpc": "2.0", **message}), flush=True)


for line in sys.stdin:
    m = json.loads(line)
    method, p, result = m.get("method"), m.get("params") or {}, {}
    if "id" not in m or method is None:
        continue
    if method == "initialize":
        version = "10.0.0" if DOES == "old" else "10.11.0"
        result = {"protocolVersion": 1, "agentInfo": {"name": "gitlab-duo", "version": version}}
    elif DOES == "signed out":
        send(id=m["id"], error={"code": -32000, "message": "Authentication required"})
        continue
    elif method in ("session/new", "session/resume"):
        result = {"sessionId": p.get("sessionId", "s-1")}
    elif method == "session/set_config_option":
        result = {"configOptions": [{"id": "mode", "currentValue": p["value"]}]}
    elif method == "session/prompt":
        with open(HOME + "/prompts", "a") as f:
            f.write(p["prompt"][0]["text"] + "\n")
        call = {"toolCallId": "t1", "title": "git status", "kind": "execute", "rawInput": {"command": "git status"}}
        send(id="q1", method="session/request_permission", params={
            "sessionId": p["sessionId"], "toolCall": call, "options": [
                {"optionId": "yes", "kind": "allow_once"}, {"optionId": "no", "kind": "reject_once"}]})
        said = json.loads(sys.stdin.readline())["result"]["outcome"]

        def update(what, **more):
            send(method="session/update", params={"sessionId": p["sessionId"], "update": {"sessionUpdate": what, **more}})

        def says(message, *pieces):
            for piece in pieces:
                update("agent_message_chunk", messageId=message, content={"type": "text", "text": piece})

        says("m0", "I look at ", "a file first.")
        update("tool_call", toolCallId="t2", title="Read a.txt", kind="read", status="pending")
        update("tool_call_update", toolCallId="t2", status="completed", rawOutput="ANSWERED")
        says("m1", "The answer ", "was %s." % said.get("optionId"))
        result = {"stopReason": "end_turn"}
    send(id=m["id"], result=result)
