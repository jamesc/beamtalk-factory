#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# A stand-in for the claude CLI that takes one or two seconds per turn, for
# killing the service at random moments. It writes a line to $FAKE_LOG when it
# starts, gets a prompt and ends a turn: "<ms> <what> <pid> <workspace>". One in
# four doesn't know the session it is asked to resume. It also writes `late` when
# the journal already has the turn it is prompted for, and `blind` when it can't
# find the journal.
sid=session-$$-$(date +%s%N)
key=$(basename "$PWD")
journal=$(dirname "$(dirname "$PWD")")/journal/$key.jsonl
lost=
note() { echo "$(date +%s%3N) $1 $$ $key" >> "$FAKE_LOG"; }
while [ $# -gt 0 ]; do
  if [ "$1" = --resume ]; then
    sid=$2
    [ $(($$ % 4)) -eq 0 ] && lost=yes
  fi
  shift
done
note start
# 0.2 to 1.2 seconds
pause() { sleep "$(awk -v n="$(date +%N | cut -c1-6)" 'BEGIN { print 0.2 + (n % 1000) / 1000 }')"; }
while read -r line; do
  # Like the real CLI: nothing is printed before this request or a prompt.
  case "$line" in *'"subtype":"initialize"'*)
    echo '{"type":"control_response","response":{"subtype":"success","request_id":"agents-initialize","response":{}}}'
    continue ;;
  esac
  if [ -n "$lost" ]; then
    echo '{"type":"result","subtype":"error_during_execution","is_error":true,"errors":["No conversation found with session ID: '"$sid"'"]}'
    exit 1
  fi
  note prompt
  if [ ! -e "$journal" ]; then note blind
  elif grep -q RunTurnCompleted "$journal"; then note late; fi
  echo '{"type":"system","subtype":"init","session_id":"'"$sid"'"}'
  pause
  echo '{"type":"assistant","text":"working"}'
  pause
  note done
  echo '{"type":"result","subtype":"success","usage":{"input_tokens":5,"output_tokens":6}}'
done
