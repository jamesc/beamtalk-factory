#!/usr/bin/env bash
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Runs the tests of containers with the real Podman, as an ordinary user. It builds the image of
# nono as the command does, and a small one with curl. A test that is skipped is an error here.
set -euo pipefail

cli=${1:?which command, such as cli/factory}
echo "$(podman --version), $(uname -r)"
"$cli" image build nono

podman build -q -t localhost/factory-test:latest - <<'FROM'
FROM docker.io/library/debian:trixie-slim
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
FROM

id() { podman image inspect --format '{{.Id}}' "localhost/$1:latest"; }
FACTORY_TEST_IMAGE=$(id factory-test)
FACTORY_TEST_NONO=$(id factory-nono)
export FACTORY_TEST_IMAGE FACTORY_TEST_NONO

said=$(mktemp)
trap 'rm -f "$said"' EXIT
beamtalk test test/containers/container_podman_test.bt 2>&1 | tee "$said"
read -r tests passed < <(sed -nE 's/^.*file\(s\), ([0-9]+) tests, ([0-9]+) passed.*$/\1 \2/p' "$said")
if [ "$tests" != "$passed" ]; then
    echo "only $passed of $tests ran and passed"
    exit 1
fi
