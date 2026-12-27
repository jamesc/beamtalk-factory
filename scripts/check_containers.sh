#!/usr/bin/env bash
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Runs the tests of containers with the real Podman, as an ordinary user. It builds the image of
# nono as the command does, and a small one with curl. A test that is skipped is an error here.
set -euo pipefail

cli=${1:?which command, such as cli/factory}
echo "$(podman --version), $(uname -r)"
"$cli" image build nono

# With what stands in for the internet when keys are tried, and an authority of its own for that.
podman build -q -t localhost/factory-test:latest -f - test/fixtures <<'FROM'
FROM docker.io/library/debian:trixie-slim
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends curl ca-certificates python3 openssl && rm -rf /var/lib/apt/lists/*
COPY stand_in.py /stand-in/stand_in.py
WORKDIR /stand-in
RUN openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=stand-in CA" -keyout ca.key -out ca.pem \
 && openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=stand-in" -CA ca.pem -CAkey ca.key \
      -addext "basicConstraints=critical,CA:FALSE" \
      -addext "subjectAltName=DNS:*.example.com,DNS:registry.npmjs.org" -keyout host.key -out host.pem \
 && chmod 644 host.key
FROM

# The same nono, but it trusts that authority. Only for these tests.
podman build -q -t localhost/factory-nono-trusting:latest - <<'FROM'
FROM localhost/factory-test:latest AS stand-in
FROM localhost/factory-nono:latest
USER 0
COPY --from=stand-in /stand-in/ca.pem /stand-in.pem
RUN cat /stand-in.pem >>/etc/ssl/certs/ca-certificates.crt
USER 1000:1000
FROM

id() { podman image inspect --format '{{.Id}}' "localhost/$1:latest"; }
FACTORY_TEST_IMAGE=$(id factory-test)
FACTORY_TEST_NONO=$(id factory-nono)
FACTORY_TEST_NONO_TRUSTING=$(id factory-nono-trusting)
export FACTORY_TEST_IMAGE FACTORY_TEST_NONO FACTORY_TEST_NONO_TRUSTING

said=$(mktemp)
trap 'rm -f "$said"' EXIT
for name in container_podman_test container_keys_podman_test; do
    echo "== $name"
    beamtalk test "test/containers/$name.bt" 2>&1 | tee "$said"
    read -r tests passed < <(sed -nE 's/^.*file\(s\), ([0-9]+) tests, ([0-9]+) passed.*$/\1 \2/p' "$said")
    if [ "$tests" != "$passed" ]; then
        echo "only $passed of $tests ran and passed"
        exit 1
    fi
done
