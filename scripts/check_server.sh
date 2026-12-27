#!/usr/bin/env bash
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Sets up a server with server/factory-server, and does to it what happens to one: a kill, a
# reboot, an update, one that doesn't start, a definition that is refused, going back, a backup and
# its restore, a disk that is full. The server is a container with systemd, and the agent is
# test/fixtures/slow_claude.sh. The tools are the real ones, so it needs the internet.
#
# usage: scripts/check_server.sh          needs docker, and removes its container at the end
#        scripts/check_server.sh inside first|second     what runs in the container, as root
set -euo pipefail
umask 022

NAME=factory-server-check
CHECKOUT=/checkout
TEST=/srv/test
JOURNAL=/srv/factory/data/journal
LOG=/srv/factory/data/agents.log
PLANTED=sk-ant-oat01-planted-key

outside() {
  local here
  here=$(cd "$(dirname "$0")/.." && pwd)
  docker build -q -t $NAME - <<'D'
FROM ubuntu:24.04
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends \
    systemd systemd-sysv dbus sudo ca-certificates curl git iproute2
RUN systemctl mask systemd-resolved.service systemd-networkd.service console-getty.service
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
D
  # Not a boundary: systemd needs the rights, and the machine is to be thrown away.
  docker run -d --name $NAME --privileged --cgroupns=private --tmpfs /run --tmpfs /tmp:exec \
    -v "$here:$CHECKOUT:ro" $NAME >/dev/null
  trap 'docker rm -f $NAME >/dev/null' EXIT
  docker exec $NAME $CHECKOUT/scripts/check_server.sh inside first
  docker restart $NAME >/dev/null
  docker exec $NAME $CHECKOUT/scripts/check_server.sh inside second
}

# --- In the container ---

wrong=0
check() { # what, command...
  local what=$1
  shift
  if "$@" >/tmp/said 2>&1; then
    echo "ok    $what"
  else
    echo "WRONG $what"
    tail -15 /tmp/said | sed 's/^/      /'
    wrong=1
  fi
}

soon() { # command...; true once it is, within a minute
  local tries
  for tries in $(seq 120); do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep 0.5
  done
  echo "not after $tries tries: $*"
  return 1
}

not() { ! "$@"; }
last() { tail -n 1 "$JOURNAL/$1.jsonl" | jq -r "$2"; }
is() { [ "$(last "$1" .kind)" = "$2" ]; }
answer() { factory answer "$1" "go on" --question "$(last "$1" .id)"; }
at() { basename "$(readlink /opt/factory/"$1")"; }
main_pid() { systemctl show -p MainPID --value factory; }
answers() { curl -fsS http://127.0.0.1:8630/api/service; }
says() { factory status | tr -s ' \n' ' ' | grep -q "$1"; }

add_tasks() { # as a service finds them at its start
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$CHECKOUT/scripts python3 - "$@" <<'P'
import json, sys, time
from kill_rounds import BLUEPRINT, GATED
for task in sys.argv[1:]:
    data = {"source": "manual", "prompt": "p", "target": "foreman"}
    if task[0] != "t":
        data["blueprint"] = GATED if task[0] == "g" else BLUEPRINT
    event = {"v": 1 if task[0] == "t" else 2, "id": 1, "task": task, "at": int(time.time() * 1000), "kind": "TaskCreated", "data": data}
    with open(f"/srv/factory/data/journal/{task}.jsonl", "w") as out:
        out.write(json.dumps(event) + "\n")
P
  chown factory: $JOURNAL/*.jsonl
}

commit() { # repository, message
  git -C "$TEST/$1" add -A
  git -C "$TEST/$1" -c user.name=t -c user.email=t@example.com commit -q -m "$2"
}

repositories() {
  mkdir -p $TEST
  git config --system --add safe.directory '*'
  git clone -q $CHECKOUT $TEST/factory
  git -C $TEST/factory checkout -q -B trial
  # Only the definition is made up. What installs the tools is the real one.
  git clone -q --depth 1 https://github.com/jamesc/beamtalk.git $TEST/definition
  git -C $TEST/definition checkout -q -B trial
  local tree=$TEST/definition/factory worker
  rm -rf "${TEST:?}/definition/factory"
  mkdir -p $tree/workers/{foreman,helper,reviewer}
  printf 'schemaVersion: "0.2.0"\nname: f\nrepositories:\n  - owner: acme\n    name: app\n    deferred: true\nworkerDefaults:\n  model: m\n' >$tree/factory.yaml
  printf -- '---\nworkerRole: foreman\nharness:\n  type: claude-code\n---\nDo work.\n' >$tree/workers/foreman/worker.md
  for worker in helper reviewer; do
    printf -- '---\ndescription: d\nharness:\n  type: claude-code\n---\nDo work.\n' >$tree/workers/$worker/worker.md
  done
  echo 'default: {level: edit}' >$TEST/definition/docs/development/factory-permissions.example.yaml
  commit definition "A made-up definition"
  mkdir -p /etc/factory
  cat >/etc/factory/server.conf <<T
FACTORY_REPO=$TEST/factory
FACTORY_REF=trial
DEFINITION_REPO=$TEST/definition
DEFINITION_REF=trial
T
}

agent() { # stands before the real one on the PATH
  { sed -n 1p $CHECKOUT/test/fixtures/slow_claude.sh
    echo "FAKE_LOG=$LOG"
    # shellcheck disable=SC2016
    echo '[ "$CLAUDE_CODE_OAUTH_TOKEN" = "'$PLANTED'" ] && echo "0 token 0 -" >>"$FAKE_LOG"'
    sed 1d $CHECKOUT/test/fixtures/slow_claude.sh; } >/home/factory/.cargo/bin/claude
  chmod 755 /home/factory/.cargo/bin/claude
}

first() {
  local before was pid file
  repositories
  echo "== setup"
  $TEST/factory/server/factory-server --yes setup >/tmp/setup.log 2>&1 || { tail -60 /tmp/setup.log; exit 1; }
  check "the service runs and answers" answers
  check "nothing listens to the outside" not grep -q "listen to the outside" <(factory-server check)
  check "the agent's real program starts as the user" sudo -iu factory claude --version
  check "a second setup is quick and changes nothing" timeout 90 factory-server --yes setup
  check "agents can't change what runs" not runuser -u factory -- touch /opt/factory/current/x

  echo "== keys"
  agent
  echo $PLANTED | factory-server keys CLAUDE_CODE_OAUTH_TOKEN >/tmp/keys.log 2>&1
  check "a key isn't shown" not grep -q planted /tmp/keys.log
  check "only root can read the file" [ "$(stat -c '%U %a' /etc/factory/keys.env)" = "root 600" ]
  check "systemctl doesn't show the key" not grep -q planted <(systemctl show factory)
  check "a key with a space in it is refused" not factory-server keys GH_TOKEN <<<"a b"
  add_tasks t-1 g-1 g-2 g-3 g-4 c-1
  systemctl restart factory
  check "a task runs to its end" soon is t-1 TaskCompleted
  check "the agent got the key" grep -q token $LOG
  for task in g-1 g-2 g-3 g-4; do check "$task waits at its gate" soon is $task GateOpened; done

  echo "== kill -9"
  soon grep -q "route-one:1 .* c-1" $LOG
  was=$(pgrep -u factory -f 'bin/claude' | head -1)
  pid=$(main_pid)
  kill -9 "$pid"
  check "no agent outlives the service" soon not kill -0 "$was"
  check "systemd starts it again" soon answers
  check "it is another process" not [ "$(main_pid)" = "$pid" ]
  check "the task at a gate still waits" is g-1 GateOpened
  check "it takes the answer" answer g-1
  check "and goes on to its end" soon is g-1 TaskCompleted

  echo "== update and back"
  before="$(at current) $(at definition)"
  echo x >>$TEST/factory/README.md
  commit factory "Newer"
  echo '# newer' >>$TEST/definition/factory/factory.yaml
  commit definition "Newer"
  check "update" factory-server --yes update
  check "both are newer" not grep -q "$(at current)\|$(at definition)" <<<"$before"
  check "a task that was open still waits" soon is g-2 GateOpened
  was="$(at current) $(at definition)"
  check "back" factory-server --yes back
  check "both are as before" [ "$(at current) $(at definition)" = "$before" ]
  check "back once more" factory-server --yes back
  check "both are the newer ones" [ "$(at current) $(at definition)" = "$was" ]
  check "the open task takes its answer" answer g-2
  check "and goes on to its end" soon is g-2 TaskCompleted

  echo "== what can't work"
  sed -i 's|^ExecStart=.*|ExecStart=/bin/false|' $TEST/factory/server/factory.service
  commit factory "Doesn't start"
  check "an update that doesn't start fails" not factory-server --yes update
  check "the one before runs again" [ "$(at current)" = "${was% *}" ]
  check "and answers" answers
  git -C $TEST/factory reset -q --hard HEAD~1
  printf -- '---\nworkerRole: nobody\n---\nx\n' >$TEST/definition/factory/workers/foreman/worker.md
  commit definition "Refused"
  check "an update to a refused definition fails" not factory-server --yes update
  check "the one before counts again" [ "$(at definition)" = "${was#* }" ]
  check "status finds nothing wrong with it" soon not says "definition in"
  git -C $TEST/definition reset -q --hard HEAD~1

  echo "== backup and restore"
  check "backup" factory-server backup
  file=$(find /var/backups/factory -name '*.tar.gz' | sort | tail -1)
  check "it holds no key" not grep -q planted <(tar -xzOf "$file")
  answer g-3 >/dev/null
  check "a task ends after the backup" soon is g-3 TaskCompleted
  check "restore" factory-server --yes restore "$file"
  check "the task is as it was in the backup" is g-3 GateOpened
  check "the history before it is kept" grep -q TaskCompleted /srv/factory/data/before-restore-*/journal/g-3.jsonl
  check "the task takes its answer again" answer g-3
  check "and goes on to its end" soon is g-3 TaskCompleted

  echo "== what the timers do"
  echo KEEP_DAYS=0 >>/etc/factory/server.conf
  check "the nightly run" systemctl start factory-nightly
  check "it removed a task that was over" [ ! -e $JOURNAL/t-1.jsonl ]
  check "and left an open one" [ -e $JOURNAL/g-4.jsonl ]
  echo DISK_PERCENT=1 >>/etc/factory/server.conf
  systemctl start factory-watch
  check "a full disk is a problem in status" says "% full"
  check "and is told at the login" grep -q "% full" <(/etc/update-motd.d/60-factory)
  sed -i /DISK_PERCENT/d /etc/factory/server.conf
  echo DISK_FREE_GB=0 >>/etc/factory/server.conf
  systemctl start factory-watch
  check "the warning goes by itself" not says "% full"

  echo "== stop"
  check "a stop is clean" systemctl stop factory
  check "systemd saw no failure" [ "$(systemctl show -p Result --value factory)" = success ]
  check "nothing of the user is left" not pgrep -u factory
  systemctl start factory
}

second() {
  echo "== after a reboot"
  check "the service is there by itself" soon answers
  check "the open task still waits" is g-4 GateOpened
  check "it takes the answer" answer g-4
  check "and goes on to its end" soon is g-4 TaskCompleted
  check "the timers are set" [ "$(systemctl is-active factory-nightly.timer factory-watch.timer | sort -u)" = active ]
}

case "${1:-}" in
  '') outside ;;
  inside) "$2"; exit $wrong ;;
  *) sed -n '5,13s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac
