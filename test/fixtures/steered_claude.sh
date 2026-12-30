#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# What the claude CLI does with a message that comes during a turn. With the prompt TOOL a tool
# runs until then, and the message is read next. With ANSWER the turn ends as if there was none,
# and the CLI goes on by itself for the message; by then a server of its list has failed.
sid=steered-session
init() {
  echo '{"type":"system","subtype":"init","session_id":"'"$sid"'","capabilities":["msg_lifecycle_v1"],"mcp_servers":[{"name":"linear","status":"'"$1"'"}]}'
}
state() {
  echo '{"type":"command_lifecycle","command_uuid":"'"$id"'","state":"'"$1"'"}'
}
result() {
  echo '{"type":"result","subtype":"success","result":"'"$1"'","usage":{"input_tokens":5,"output_tokens":6}}'
}
while read -r line; do
  case "$line" in *'"subtype":"initialize"'*)
    echo '{"type":"control_response","response":{"subtype":"success","request_id":"agents-initialize","response":{}}}'
    continue ;;
  esac
  init connected
  echo '{"type":"assistant","message":{"id":"m1","content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":"make"}}]}}'
  read -r more
  id=$(printf '%s' "$more" | sed 's/.*"uuid":"\([^"]*\)".*/\1/')
  said=$(printf '%s' "$more" | sed 's/.*"content":"\([^"]*\)".*/\1/')
  state queued
  echo '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"t1","content":"ok"}]}}'
  case "$line" in *ANSWER*)
    result "done"
    init failed ;;
  esac
  state started
  result "heard: $said"
  state completed
done
