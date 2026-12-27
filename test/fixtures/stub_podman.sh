#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# A stand-in for `podman`: a "container" is a process group of this machine. It keeps what it
# knows in the directory `state` beside this script:
#
#   calls          each call, one line
#   <name>.pid     the process of a container, <name>.label its label
#   no-ps          if there, Podman can't list anything
#   stubborn       if there, the next `rm` only ends the process and fails, as the real one does
#   broken         if there, `run` fails with these words before the program starts
#   kills, refused what the kernel is to have counted
#   no-limits      if there, the kernel limits nothing
state=$(dirname "$0")/state
mkdir -p "$state"
{ printf '%s ' "$@" | tr '\n' ' '; echo; } >>"$state/calls"
command=$1
shift

end() {
  pid=$(cat "$state/$1.pid" 2>/dev/null) && kill -9 -"$pid" 2>/dev/null
}

forget() {
  rm -f "${state:?}/${1:?}.pid" "${state:?}/${1:?}.label"
}

case $command in
  run)
    while :; do
      case $1 in
        --name=*) name=${1#*=} ;;
        --label=*) label=${1##*=} ;;
        --env-file=*) env=${1#*=} ;;
        --workdir=*) dir=${1#*=} ;;
        --volume=*:/run/factory:*) report=${1#*=}; report=${report%%:*} ;;
        --*) ;;
        *) break ;;
      esac
      shift
    done
    if [ -f "$state/broken" ]; then
      cat "$state/broken" >&2
      exit 125
    fi
    shift
    # sh -c <reporter>, which finds the files of a real container elsewhere here
    reporter=$(printf '%s' "$3" | sed "s|/run/factory|$report|; s|/sys/fs/cgroup|$state|g")
    shift 3
    for kind in memory pids; do
      : >"$state/$kind.events"
      if [ -f "$state/no-limits" ]; then echo max; else echo 100; fi >"$state/$kind.max"
    done
    [ -f "$state/kills" ] && echo "oom_kill $(cat "$state/kills")" >"$state/memory.events"
    [ -f "$state/refused" ] && echo "max $(cat "$state/refused")" >"$state/pids.events"
    set -- /bin/sh -c "$reporter" "$@"
    while IFS= read -r line; do set -- "$line" "$@"; done <"$env"
    echo "$label" >"$state/$name.label"
    cd "$dir" || exit 126
    perl -e 'setpgrp(0, 0); exec @ARGV' env -i PATH=/usr/bin:/bin "$@" &
    echo $! >"$state/$name.pid"
    wait $!
    code=$?
    forget "$name"
    exit $code
    ;;
  ps)
    if [ -f "$state/no-ps" ]; then
      echo "cannot connect" >&2
      exit 125
    fi
    case "$*" in
      *name=*)
        name=${*##*name=^}
        name=${name%\$}
        [ -f "$state/$name.label" ] && echo "$name"
        exit 0
        ;;
    esac
    wanted=
    case "$*" in *factory.task=*) wanted=${*##*factory.task=}; wanted=${wanted%% *} ;; esac
    out=
    for file in "$state"/*.label; do
      [ -f "$file" ] || continue
      label=$(cat "$file")
      [ -z "$wanted" ] || [ "$wanted" = "$label" ] || continue
      name=$(basename "$file" .label)
      out="$out${out:+,}{\"Id\":\"$name\",\"Labels\":{\"factory.task\":\"$label\"}}"
    done
    echo "[$out]"
    ;;
  kill)
    shift
    end "$1"
    ;;
  rm)
    shift 2
    for name in "$@"; do
      end "$name"
      if [ -f "$state/stubborn" ]; then
        mv "$state/stubborn" "$state/was-stubborn"
        echo "conmon is gone" >&2
        exit 125
      fi
      forget "$name"
    done
    ;;
  unshare) "$@" ;;
  info) cat "$state/info" ;;
esac
