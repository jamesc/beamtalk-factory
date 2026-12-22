#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# Speaks enough of `codex app-server` for one failing turn: without a login
# codex 0.179.0 opens a thread as usual, retries for some seconds, and then
# fails the turn like this. With `rejected` as its argument it has an API key
# that is refused.
why='Missing bearer or basic authentication in header, url: https://api.openai.com/v1/responses'
[ "$1" = rejected ] && why='Incorrect API key provided: sk-not-a*****0000., auth error: 401, auth error code: invalid_api_key'
turn() { echo '{"method":"turn/completed","params":{"threadId":"t","turn":{"id":"u","items":[],"status":"failed","error":{"message":"unexpected status 401 Unauthorized: '"$why"'"}}}}'; }
while read -r line; do
  id=$(echo "$line" | sed -n 's/.*"id":\([0-9][0-9]*\).*/\1/p')
  case "$line" in
    *'"method":"initialize"'*) echo '{"id":'"$id"',"result":{"codexHome":"'"$CODEX_HOME"'"}}' ;;
    *'"method":"config/read"'*) echo '{"id":'"$id"',"result":{"config":{}}}' ;;
    *'"method":"thread/start"'*)
      echo '{"id":'"$id"',"result":{"thread":{"id":"t"},"sandbox":{"type":"readOnly"},"approvalPolicy":"on-request","approvalsReviewer":"user"}}' ;;
    *'"method":"turn/start"'*)
      echo '{"id":'"$id"',"result":{"turn":{"id":"u"}}}'
      echo '{"method":"error","params":{"error":{"message":"Reconnecting... 2/5"},"willRetry":true}}'
      turn ;;
  esac
done
