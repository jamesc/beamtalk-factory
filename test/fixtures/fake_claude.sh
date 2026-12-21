#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# Speaks enough of the claude CLI's stream-JSON for the run tests: a boot event,
# then for each user message an init, a reply holding the token, and a result.
# A prompt with HANG gets no answer. Runs in <tmp>/ws/<key>; its process (and
# group) id goes to <tmp>/pid.
sid=fresh-session
while [ $# -gt 0 ]; do
  [ "$1" = --resume ] && sid=$2
  shift
done
echo $$ > ../../pid
echo '{"type":"system","subtype":"hook"}'
while read -r line; do
  case "$line" in *HANG*) exec sleep 600 ;; esac
  echo '{"type":"system","subtype":"init","session_id":"'"$sid"'"}'
  echo '{"type":"assistant","text":"'"$RUN_TEST_TOKEN"'"}'
  echo '{"type":"result","subtype":"success","usage":{"input_tokens":5,"output_tokens":6}}'
done
