# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Standard Beamtalk project targets.
# See: https://beamtalk.dev/docs/tooling

# Say so if Beamtalk is a build of 0.12.0 that is too old. Goes once 0.12.0 is released
_beamtalk:
    @scripts/check_beamtalk.sh

# Build the project
build: _beamtalk
    beamtalk build
    cd live && beamtalk build

# Run the test suite, without the settings of a factory that this shell may have
test: _beamtalk
    #!/usr/bin/env bash
    set -euo pipefail
    for name in $(compgen -e FACTORY_ || true); do unset "$name"; done
    beamtalk test
    cd live && beamtalk test

# Run one part of the test suite, as CI does on several machines: just test-part 2/4
test-part part: _beamtalk
    #!/usr/bin/env bash
    set -euo pipefail
    for name in $(compgen -e FACTORY_ || true); do unset "$name"; done
    python3 scripts/test_part.py {{part}}

# Run the tests of live/ alone
test-live: _beamtalk
    cd live && beamtalk test

# See that the parts of the test suite have each test class once
check-parts parts="4":
    python3 scripts/test_part.py --check {{parts}}

# Kill a real service at random moments and check that every task ends once
kill-rounds rounds="6" tasks="24": build
    python3 scripts/kill_rounds.py {{rounds}} {{tasks}}

# Build the command as cli/willow
build-cli: _beamtalk
    cd cli && beamtalk build --escript --entry "FactoryCommand main:" -o willow

# Install the command for this user, as `willow` and as `factory`
install-cli: build-cli
    scripts/install_command.sh cli/willow ~/.local/bin

# Test the command, and run each part of it against a real service
check-cli: build build-cli
    cd cli && beamtalk test
    python3 scripts/check_command.py cli/willow

# Run programs in containers with the real Podman, as an ordinary user, and try to get out
check-containers: build build-cli
    scripts/check_containers.sh cli/willow

# Set up a server in a container with systemd, and do to it what happens to one. Needs docker
check-server *args:
    scripts/check_server.sh {{args}}

# Try to get past the permissions of an agent, with the real CLIs
check-permissions: build
    python3 scripts/check_permissions.py

# Try to get out of the sandbox of an agent, with the real Claude Code, signed out
check-sandbox: build
    python3 scripts/check_sandbox.py

# See that the real CLIs get the MCP servers of a worker, and what happens without one
check-mcp-servers: build
    python3 scripts/check_mcp_servers.py

# Test the script that tries GitLab Duo's Developer flow, with a stand-in for GitLab
check-duo-trial:
    python3 scripts/check_duo_trial.py

# Test the script that reads what a host does with merges, with a stand-in for the host
check-merge-settings:
    python3 scripts/check_merge_settings.py

# See that live pages work in a real browser. Needs Playwright
check-live:
    cd live/example && beamtalk build && node browser.js

# The same for the live page of a task, with a real service and a stand-in for the agent
check-live-page: build
    node scripts/check_live_page.js

# The same for the home page, with made-up tasks
check-home-page: build
    node scripts/check_home_page.js

# See that a phone can be added and gets a message, with stand-ins for Tailscale and the push service
check-phone-page: build
    node scripts/check_phone_page.js

# Open the inbox in a browser, with a stand-in for the agent. Needs Playwright.
check-live-inbox: build
    node scripts/check_live_inbox.js

# See that open pages stay while the service is stopped, and go on after that. Needs Playwright.
check-restart: build
    node scripts/check_restart.js

# Check formatting
fmt:
    beamtalk fmt-check
    cd live && beamtalk fmt-check

# Format in place
fmt-fix:
    beamtalk fmt
    cd live && beamtalk fmt

# Lint source files
lint: _beamtalk
    beamtalk lint --warnings-as-errors
    cd live && beamtalk lint --warnings-as-errors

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
run: _beamtalk
    beamtalk run
