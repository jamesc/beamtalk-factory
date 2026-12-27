#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# Speaks enough of the claude CLI's stream-JSON for the run tests: an answer
# to `initialize`, then for each user message an init, a reply holding the token,
# and a result. With <tmp>/silent it doesn't answer `initialize`.
# <tmp>/servers has the MCP servers that it lists.
# With <tmp>/rejectedkey its turn fails with that file's text as the result.
# A prompt with HANG gets no answer, one with GARBLED two lines that are no JSON,
# and one with SURROGATE a result with half a surrogate pair in it. Runs in <tmp>/ws/<key>; its process (and
# group) id goes to <tmp>/pid. With <tmp>/forgotten it knows no session to
# resume and exits, once <tmp>/held is gone; with <tmp>/swapped it resumes
# another one; with <tmp>/rejected it fails the first turn of a resume with that
# file's text.
sid=fresh-session
plugin=
printf '%s\n' "$@" > ../../args
rejected=
while [ $# -gt 0 ]; do
  if [ "$1" = --resume ]; then
    sid=$2
    if [ -e ../../forgotten ]; then
      while [ -e ../../held ]; do sleep 0.02; done
      exit 1
    fi
    [ -e ../../rejected ] && rejected=$(cat ../../rejected)
    [ -e ../../swapped ] && sid=other-session
  fi
  [ "$1" = --plugin-dir ] && plugin=$2
  shift
done
# Is the agent before this one still alive? A zombie is not.
if [ -e ../../pid ] && ps -o stat= -p "$(cat ../../pid)" | grep -qv '^Z'; then
  touch ../../overlap
fi
echo $$ > ../../pid
# The skills it finds when it starts.
rm -rf ../../skills-seen
[ -n "$plugin" ] && cp -Rp "$plugin/skills" ../../skills-seen
# A CLI that ends at once, with this file's text on stderr.
if [ -e ../../broken ]; then
  cat ../../broken >&2
  exit 1
fi
while read -r line; do
  # Like the real CLI: nothing is printed before this request or a prompt.
  case "$line" in *'"subtype":"initialize"'*)
    [ -e ../../silent ] ||
      echo '{"type":"control_response","response":{"subtype":"success","request_id":"agents-initialize","response":{}}}'
    continue ;;
  esac
  # Like the real one when nobody is signed in.
  if [ -e ../../signedout ]; then
    echo '{"type":"system","subtype":"init","session_id":"'"$sid"'"}'
    echo '{"type":"result","subtype":"success","is_error":true,"result":"Not logged in · Please run /login"}'
    exit 1
  fi
  if [ -n "$rejected" ]; then
    echo '{"type":"result","subtype":"error_during_execution","is_error":true,"errors":["'"$rejected"'"]}'
    exit 1
  fi
  if [ -e ../../rejectedkey ]; then
    echo '{"type":"result","subtype":"success","is_error":true,"result":"'"$(cat ../../rejectedkey)"'"}'
    exit 1
  fi
  case "$line" in *HANG*) exec sleep 600 ;; *GARBLED*)
    echo '{"type":"assistant",'
    echo '{"type":"result",'
    exec sleep 600 ;;
  esac
  case "$line" in *SURROGATE*)
    printf '%s\n' '{"type":"result","subtype":"success","result":"cut \ud83d"}'
    continue ;;
  esac
  # Ignores the request to end, so it lives until it is killed.
  case "$line" in *STUBBORN*)
    trap '' TERM
    touch ../../stubborn
    while :; do sleep 0.05; done ;;
  esac
  case "$line$([ -e ../../forgotten ] && echo again)" in *again) ;; *DIE*)
    echo '{"type":"system","subtype":"init","session_id":"'"$sid"'"}'
    touch ../../forgotten
    exit 1 ;;
  esac
  echo '{"type":"system","subtype":"init","session_id":"'"$sid"'","mcp_servers":['"$(cat ../../servers 2>/dev/null)"']}'
  echo '{"type":"assistant","text":"'"$RUN_TEST_TOKEN"'"}'
  echo '{"type":"result","subtype":"success","usage":{"input_tokens":5,"output_tokens":6},"modelUsage":{"m":{"inputTokens":7,"outputTokens":8,"cacheReadInputTokens":90,"cacheCreationInputTokens":10}}}'
done
