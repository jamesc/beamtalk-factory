#!/bin/sh
# Phoenix's two scripts (both MIT) and idiomorph (0BSD) from npm, by version. They aren't in the repository.
set -e
cd "$(dirname "$0")/.."; mkdir -p static; tmp=$(mktemp -d)
for p in phoenix@1.8.19 phoenix_live_view@1.2.18; do (cd "$tmp" && tar xzf "$(npm pack -s "$p")" && cp package/priv/static/phoenix*.min.js . && rm -r package); done
(cd "$tmp" && tar xzf "$(npm pack -s idiomorph@0.9.0)" && cp package/dist/idiomorph.min.js .)
cp "$tmp"/*.min.js check/start.js check/small.js static/; rm -r "$tmp"; ls -l static
