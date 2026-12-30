#!/usr/bin/env bash
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Shows what Willow gives to an agent of a work item on GitLab, without a service and without a
# task. It only reads. Use a project of your own to try it:
#
#   bash scripts/try_git_lab_item.sh ~/.config/factory/permissions.yaml 'gitlab.com:group/project#58'
#
# The project needs an entry under `issues` in that file, and the token is in the variable that the
# entry names. With the name of that variable as a third word, the script asks for the token without
# showing it.
set -euo pipefail

file=${1:?which permissions file}
item=${2:?which work item, such as gitlab.com:group/project#58}
file=$(realpath "$file")
cd "$(dirname "$0")/.."

if [ -n "${3:-}" ]; then
    [[ $3 =~ ^[A-Z][A-Z0-9_]*$ ]] || { echo "the third word is the name of a variable" >&2; exit 1; }
    IFS= read -rsp "The token for $3 (it isn't shown): " token
    echo
    export "$3=$token"
fi
beamtalk run ItemTrial main: -- "$file" "$item"
