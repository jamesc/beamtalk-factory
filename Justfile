# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Standard Beamtalk project targets.
# See: https://beamtalk.dev/docs/tooling

# Build the project
build:
    beamtalk build

# Run the test suite
test:
    beamtalk test

# Kill a real service at random moments and check that every task ends once
kill-rounds rounds="6" tasks="24": build
    python3 scripts/kill_rounds.py {{rounds}} {{tasks}}

# Build the command `factory` as cli/factory
build-cli:
    cd cli && beamtalk build --escript --entry "FactoryCommand main:" -o factory

# Install the command for this user
install-cli: build-cli
    mkdir -p ~/.local/bin
    install -m 755 cli/factory ~/.local/bin/factory

# Test the command, and run each part of it against a real service
check-cli: build build-cli
    cd cli && beamtalk test
    python3 scripts/check_command.py cli/factory

# Run programs in containers with the real Podman, as an ordinary user, and try to get out
check-containers: build build-cli
    scripts/check_containers.sh cli/factory

# Set up a server in a container with systemd, and do to it what happens to one. Needs docker
check-server:
    scripts/check_server.sh

# Try to get past the permissions of an agent, with the real CLIs
check-permissions: build
    python3 scripts/check_permissions.py

# See that the real CLIs get the MCP servers of a worker, and what happens without one
check-mcp-servers: build
    python3 scripts/check_mcp_servers.py

# Check formatting
fmt:
    beamtalk fmt-check

# Format in place
fmt-fix:
    beamtalk fmt

# Lint source files
lint:
    beamtalk lint --warnings-as-errors

# Remove build artifacts
clean:
    rm -rf _build

# Full CI check (fmt + lint + build + test)
ci: fmt lint build test

# Tag a release from beamtalk.toml version
release:
    #!/usr/bin/env bash
    set -euo pipefail
    version=$(grep '^version' beamtalk.toml | head -1 | sed 's/.*= *"\(.*\)"/\1/')
    git tag "v${version}"
    echo "Tagged v${version}"

# Push release tags to origin
publish:
    git push origin --tags

# Run the application
run:
    beamtalk run
