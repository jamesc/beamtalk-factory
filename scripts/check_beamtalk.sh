#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# Says so if the Beamtalk on the PATH is a development build of 0.12.0 that is too old for the
# factory. `min-beamtalk` in beamtalk.toml can't: for it, each build of 0.12.0 is 0.12.0. A release that is
# too old is refused by Beamtalk itself.
#
# Once 0.12.0 is released: delete this script, and what calls it in the Justfile and
# server/factory-server.
set -eu

needed=2026-12-29

# Such as `beamtalk 0.12.0-nightly+3f55410 (2026-12-29)`. A release has no date.
said=$(beamtalk --version)
built=$(printf '%s\n' "$said" | sed -n 's/^beamtalk 0\.12\.0-.*(\([0-9]\{4\}-[0-9][0-9]-[0-9][0-9]\)).*/\1/p')
[ -n "$built" ] || exit 0
[ "$(printf '%s' "$built" | tr -d -)" -lt "$(printf '%s' "$needed" | tr -d -)" ] || exit 0

cat >&2 <<T
This Beamtalk is too old for the factory: it is of $built, and one of $needed or later is needed.
  $said
Stop the service first if it runs: \`beamtalk workspace stop\`. Then
  if you installed Beamtalk:            curl -fsSL https://beamtalk.dev/install.sh | sh -s -- --nightly
  if you build it from its repository:  git pull && just dist     (there; \`just build\` isn't enough)
T
exit 1
