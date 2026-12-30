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
#
# In a task with a blueprint it logs what it is asked and how many turns the
# journal has by then, such as `route-one:1`, and answers so that the task takes
# the way that scripts/kill_rounds.py expects. A question that comes back after a
# bad answer is `again-one`. In a task whose id begins with x- each turn of the stage `one` leaves a
# commit, as that of an agent does that fixes something. `entry-one` is the turn about its failed
# entry check.
# Milliseconds; `date` of macOS has none.
now() { perl -MTime::HiRes=time -e 'printf "%d", time * 1000'; }
sid=session-$$-$(now)
key=$(basename "$PWD")
journal=$(dirname "$(dirname "$PWD")")/journal/$key.jsonl
lost=
note() { echo "$(now) $1 $$ $key" >> "$FAKE_LOG"; }
while [ $# -gt 0 ]; do
  if [ "$1" = --resume ]; then
    sid=$2
    [ $(($$ % 4)) -eq 0 ] && lost=yes
  fi
  shift
done
note start
# 0.2 to 1.2 seconds
pause() { sleep "$(awk -v n="$(now)" 'BEGIN { print 0.2 + (n % 1000) / 1000 }')"; }
choose() { said='{\\"choice\\":\\"'$1'\\",\\"reason\\":\\"because\\"}'; }
# An empty commit in the clone `app`. It is put in place by a rename, as git's own way would leave a
# lock file if it were killed in it.
commit() {
  new=$(git -C app -c user.name=a -c user.email=a@example.com commit-tree 'HEAD^{tree}' -p HEAD -m "turn $1") || return
  ref=app/.git/$(git -C app symbolic-ref -q HEAD || echo HEAD)
  mkdir -p "$(dirname "$ref")" && echo "$new" > app/.git/new-commit && mv app/.git/new-commit "$ref"
}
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
  turns=0
  [ -e "$journal" ] && turns=$(grep -c '"kind":"RunTurnCompleted"' "$journal")
  said="turn $turns"
  asked=
  case "$line" in
    *'Your last answer was not accepted'*'Choose exactly one'*) asked=again-one ;;
    *'Choose exactly one'*) asked=route-one ;;
    *'one stage of a larger task: `one`. Its work has not begun'*) asked=entry-one ;;
    *'one stage of a larger task: `one`'*) asked=stage-one ;;
    *'one stage of a larger task: `two`'*) asked=stage-two ;;
    *'one stage of a larger task: `three`'*) asked=stage-three ;;
    *'one stage of a larger task: `four`'*) asked=stage-four ;;
  esac
  if [ ! -e "$journal" ]; then note blind
  elif [ -n "$asked" ]; then note "$asked:$turns"
  elif [ "$turns" -gt 0 ]; then note late; fi
  case "$key:$asked:$line" in
    g-*:route-one:*'> go on'*) ;;
    g-*:route-one:*) note unanswered ;;
  esac
  case "$key:$asked:$turns" in
    b-*:route-one:1) choose stage:nowhere ;;
    b-*:again-one:*) choose stage:one ;;
    n-*:route-one:*) choose stage:deep ;;
    h-*:route-one:* | h-*:again-one:[23]) choose gate:one ;;
    *:route-one:* | *:again-one:*) choose stage:two ;;
  esac
  echo '{"type":"system","subtype":"init","session_id":"'"$sid"'"}'
  case "$key:$asked" in c-*:route-one)
    # Never answers, but doesn't outlive the service.
    while kill -0 "$PPID" 2>/dev/null; do sleep 0.3; done
    exit 1 ;;
  esac
  pause
  echo '{"type":"assistant","text":"working"}'
  case "$key:$asked" in x-*:entry-one | x-*:stage-one) commit "$turns" ;; esac
  pause
  note done
  echo '{"type":"result","subtype":"success","result":"'"$said"'","usage":{"input_tokens":5,"output_tokens":6}}'
done
