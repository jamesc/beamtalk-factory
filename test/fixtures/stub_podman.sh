#!/bin/sh
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
#
# A stand-in for `podman`: a "container" is a process group of this machine. It keeps what it
# knows in the directory `state` beside this script:
#
#   calls          each call, one line
#   <name>.pid     the process of a container, <name>.label its label
#   <name>.cgroup  what the kernel says of it. Each has its own: one that starts would else empty
#                  these files while another reads its limits, which then ends without any
#   no-ps          if there, Podman can't list anything
#   stubborn       if there, the next `rm` only ends the process and fails, as the real one does
#   broken         if there, `run` fails with these words before the program starts
#   kills, refused what the kernel is to have counted
#   no-limits      if there, the kernel limits nothing
#   <name>.net     a network, with its label
#   no-<command>   if there, that command fails: no-network, no-create, no-start, no-rules
#   no-ca          if there, nono makes no certificate
#   log            what nono logged
#   keys           the files with keys that nono was made with, <name>:<key>
#   ended          if there, nono doesn't run any more
#   info           what Podman says about itself
#   image.<name>   what it says of an image of that name or id, with _ for / and :
state=$(dirname "$0")/state
mkdir -p "$state"
{ printf '%s ' "$@" | tr '\n' ' '; echo; } >>"$state/calls"
command=$1
shift
# Bash, which is `sh` on a Mac, would take `${*##...}` from each word.
all="$*"

end() {
  pid=$(cat "$state/$1.pid" 2>/dev/null) && kill -9 -"$pid" 2>/dev/null
}

forget() {
  rm -f "${state:?}/${1:?}.pid" "${state:?}/${1:?}.label"
  rm -rf "${state:?}/${1:?}.cgroup"
}

fails() {
  if [ -f "$state/no-$1" ]; then
    echo "no $1 today" >&2
    exit 125
  fi
}

name=
label=
case $command in
  network)
    verb=$1
    shift
    case $verb in
      create)
        fails network
        for word in "$@"; do
          case $word in --label=*) label=${word##*=} ;; esac
        done
        echo "$label" >"$state/$word.net"
        ;;
      connect) ;;
      rm) for word in "$@"; do rm "${state:?}/${word:?}.net"; done ;;
      ls)
        for file in "$state"/*.net; do
          [ -f "$file" ] || continue
          name=$(basename "$file" .net)
          case "$*" in
            *"name=^$name\$"* | *"factory.task=$(cat "$file")") echo "$name" ;;
          esac
        done
        ;;
    esac
    ;;
  create)
    fails create
    for word in "$@"; do
      case $word in
        --name=*) name=${word#*=} ;;
        --label=*) label=${word##*=} ;;
        --volume=*:/factory/out:*) out=${word#*=}; out=${out%%:*} ;;
        --volume=*:/factory/keys:*) keys=${word#*=}; keys=${keys%%:*} ;;
      esac
    done
    echo "$label" >"$state/$name.label"
    echo "$out" >"$state/$name.out"
    grep -r '' "$keys" | sed 's|.*/||' >"$state/keys"
    ;;
  start)
    fails start
    [ -f "$state/no-ca" ] && ca= || ca='-----BEGIN CERTIFICATE-----\nabc\n'
    printf '%s\n' "{\"port\":8080,\"ca_pem\":\"$ca\"}" >"$(cat "$state/$1.out")/info"
    ;;
  inspect)
    case "$*" in *.State.Running*) if [ -f "$state/ended" ]; then echo false; else echo true; fi; exit 0 ;; esac
    for word in "$@"; do :; done
    net=${word%-nono}
    echo "[{\"NetworkSettings\":{\"Networks\":{\"factory-outside\":{\"IPAddress\":\"10.89.0.2\",\"Gateway\":\"10.89.0.1\"},\"$net\":{\"IPAddress\":\"10.89.1.2\"}}}}]"
    ;;
  # nono says it on the second channel
  logs) cat "$state/log" >&2 ;;
  run)
    case "$*" in *"nft --file"*) fails rules; exit 0 ;; esac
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
    group=$state/$name.cgroup
    mkdir -p "$group"
    reporter=$(printf '%s' "$3" | sed "s|/run/factory|$report|; s|/sys/fs/cgroup|$group|g")
    shift 3
    for kind in memory pids; do
      : >"$group/$kind.events"
      if [ -f "$state/no-limits" ]; then echo max; else echo 100; fi >"$group/$kind.max"
    done
    [ -f "$state/kills" ] && echo "oom_kill $(cat "$state/kills")" >"$group/memory.events"
    [ -f "$state/refused" ] && echo "max $(cat "$state/refused")" >"$group/pids.events"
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
        name=${all##*name=^}
        name=${name%%(*}
        for each in "$name" "$name-nono"; do
          [ -f "$state/$each.label" ] && echo "$each"
        done
        exit 0
        ;;
    esac
    wanted=
    case "$*" in *factory.task=*) wanted=${all##*factory.task=}; wanted=${wanted%% *} ;; esac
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
  image)
    for word in "$@"; do :; done
    cat "$state/image.$(echo "$word" | tr '/:' '__')" 2>/dev/null || {
      echo "no such image" >&2
      exit 125
    }
    ;;
esac
