#!/usr/bin/env bash
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Tries once with the real GitHub what Willow does with issues. docs/github-trial.md says what it
# needs and what it leaves behind. Use a repository that is there for tests:
#
#   bash scripts/try_git_hub_issues.sh my-name/my-test-repository
set -euo pipefail

repository=${1:?which repository, such as my-name/my-test-repository}
[[ $repository =~ ^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+$ ]] \
    || { echo "say the repository as owner/name" >&2; exit 1; }
cd "$(dirname "$0")/.."

echo "This creates two issues in $repository, changes them, and closes the second one."
echo "It touches no other issue, and no code."
read -rp "Go on? Type yes: " answer
[ "$answer" = yes ] || { echo "Nothing was done."; exit 1; }
if [ -z "${GITHUB_TRIAL_TOKEN:-}" ]; then
    IFS= read -rsp "The token (it isn't shown): " GITHUB_TRIAL_TOKEN
    echo
fi
export GITHUB_TRIAL_TOKEN
echo "--- from here ---"
beamtalk run GitHubTrial main: -- "$repository"
echo "--- to here ---"
echo "To clean up: close or delete the two issues with 'Willow trial' in $repository, and revoke the token."
