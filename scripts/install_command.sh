#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# Installs the command as `willow`, and as `factory`, the older name for the same.
#
# usage: scripts/install_command.sh <built command> <folder>
#
# What has one of these names and isn't this command stays, and is named.
set -eu
[ $# = 2 ] || { sed -n '5,9s/^# \{0,1\}//p' "$0" >&2; exit 2; }
built=$1 folder=$2

# The command has the name of its package in it, so also one from before `willow`.
is_ours() { grep -qa 'bt@factory_command@' "$1" 2>/dev/null; }

free() {
  if [ -e "$1" ] || [ -L "$1" ]; then is_ours "$1"; fi
}

mkdir -p "$folder"
if ! free "$folder/willow"; then
  echo "$folder/willow is another program, so nothing was installed" >&2
  exit 1
fi
install -m 755 "$built" "$folder/willow"
echo "installed $folder/willow"
if free "$folder/factory"; then
  ln -sfn willow "$folder/factory"
  echo "installed $folder/factory, the older name for the same"
else
  echo "$folder/factory is another program and stays as it is; use willow" >&2
fi
