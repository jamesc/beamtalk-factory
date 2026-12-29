#!/usr/bin/env bash
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Sets up a server with server/factory-server, and does to it what happens to one: a kill, a
# reboot, an update, one that doesn't start, a definition that is refused, going back, a backup and
# its restore, a disk that is full, and at the end the uninstalling. Another app is there before, and
# has to stay as it was, and out of the agents' reach. The server is a container with systemd, and the agent is
# test/fixtures/slow_claude.sh. The tools are the real ones, so it needs the internet.
#
# usage: scripts/check_server.sh          needs docker, and removes its container at the end
#                                         UBUNTU=26.04 takes that version instead of 24.04
#        scripts/check_server.sh inside first|second|pages|last     what runs in the container, as root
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
  docker build -q --build-arg "UBUNTU=${UBUNTU:-24.04}" -t $NAME - <<'D'
ARG UBUNTU
FROM ubuntu:$UBUNTU
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y -q && DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends \
    systemd systemd-sysv dbus sudo ca-certificates curl git iproute2
RUN systemctl mask systemd-resolved.service systemd-networkd.service console-getty.service
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
D
  # Not a boundary: systemd needs the rights, and the machine is to be thrown away.
  docker run -d --name $NAME --privileged --cgroupns=private --tmpfs /run --tmpfs /tmp:exec \
    -v /dev:/dev -v "$here:$CHECKOUT:ro" $NAME >/dev/null
  trap 'docker rm -f $NAME >/dev/null' EXIT
  docker exec $NAME $CHECKOUT/scripts/check_server.sh inside first
  docker restart $NAME >/dev/null
  docker exec $NAME $CHECKOUT/scripts/check_server.sh inside second
  docker exec $NAME $CHECKOUT/scripts/check_server.sh inside pages
  # The browser has a container of its own, as the server's packages are compared at the end.
  docker run --rm --network container:$NAME -v "$here/scripts:/scripts:ro" -e NODE_PATH=/tmp/node_modules \
    mcr.microsoft.com/playwright:v1.63.0-noble sh -ec 'npm install --silent --prefix /tmp playwright@1.63.0
      node /scripts/check_server_page.js 8631 8632 https://server.example.ts.net:8443 ann@example.com'
  docker exec $NAME $CHECKOUT/scripts/check_server.sh inside last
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

soon() { # command...; true once it is, within two minutes
  local tries
  for tries in $(seq 240); do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep 0.5
  done
  echo "not after $tries tries: $*"
  return 1
}

not() { ! "$@"; }
last() { tail -n 1 "$JOURNAL/$1.jsonl" | jq -r "$2"; }
is() { [ "$(last "$1" .kind)" = "$2" ]; }
answer() { willow answer "$1" "go on" --question "$(last "$1" .id)"; }
at() { basename "$(readlink /opt/factory/"$1")"; }
main_pid() { systemctl show -p MainPID --value factory; }
answers() { curl -fsS http://127.0.0.1:8631/api/service; }
says() { willow status | tr -s ' \n' ' ' | grep -q "$1"; }

add_tasks() { # as a service finds them at its start
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$CHECKOUT/scripts python3 - "$@" <<'P'
import json, sys, time
from kill_rounds import BLUEPRINT, GATED, stage
BUILT = dict(BLUEPRINT, stages=[
    dict(stage("one", [{"stage": "two", "when": None}], "builder"), entryChecks=[],
         exitChecks=[{"run": "./build", "in": None, "timeoutMs": None}]),
    BLUEPRINT["stages"][1]])
for task in sys.argv[1:]:
    data = {"source": "manual", "prompt": "p", "target": "foreman"}
    if task[0] != "t":
        data["blueprint"] = {"g": GATED, "e": BUILT}.get(task[0], BLUEPRINT)
    event = {"v": {"t": 1, "e": 10}.get(task[0], 2), "id": 1, "task": task, "at": int(time.time() * 1000), "kind": "TaskCreated", "data": data}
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
  mkdir -p $tree/workers/{foreman,helper,reviewer,builder}
  printf 'schemaVersion: "0.2.0"\nname: f\nrepositories:\n  - owner: acme\n    name: app\n    deferred: true\nworkerDefaults:\n  model: m\n' >$tree/factory.yaml
  printf -- '---\nworkerRole: foreman\nharness:\n  type: claude-code\n---\nDo work.\n' >$tree/workers/foreman/worker.md
  for worker in helper reviewer; do
    printf -- '---\ndescription: d\nharness:\n  type: claude-code\n---\nDo work.\n' >$tree/workers/$worker/worker.md
  done
  printf -- '---\ndescription: d\nharness:\n  type: claude-code\nrequiredRepos:\n  - owner: acme\n    name: app\n---\nDo work.\n' >$tree/workers/builder/worker.md
  printf 'default: {level: edit}\nkeys: []\nreads: [acme/app]\nworkers:\n  builder:\n    level: commands\n    commands: [./build]\n' \
    >$TEST/definition/docs/development/factory-permissions.example.yaml
  commit definition "A made-up definition"
  mkdir -p /etc/factory
  cat >/etc/factory/server.conf <<T
FACTORY_REPO=$TEST/factory
FACTORY_REF=trial
DEFINITION_REPO=$TEST/definition
DEFINITION_REF=trial
DISK_GB=${TEST_DISK_GB:-20}
DISK_FREE_GB=2
KEEP_DAYS=7
MEMORY_GB=16
${TEST_SETTINGS:-}
T
}

# The repository of the tasks, a small project in Erlang, where the service sees it. Its check says
# which Erlang it found, and fails if anything of the service's own is in its environment.
erlang_project() {
  local dir=/srv/factory/app
  mkdir -p $dir/src
  echo '{erl_opts, []}.' >$dir/rebar.config
  echo '{application, app, [{description, "small"}, {vsn, "1"}, {applications, [kernel, stdlib]}]}.' >$dir/src/app.app.src
  printf -- '-module(app).\n-export([one/0]).\none() -> 1.\n' >$dir/src/app.erl
  cat >$dir/build <<'T'
#!/bin/sh
env | grep -E '^(ROOTDIR|BINDIR|EMU|PROGNAME|RELEASE_|ERL_|BEAMTALK_|NOTIFY_SOCKET|INVOCATION_ID)' && exit 1
echo "found $(command -v erl)"
erl -noshell -eval 'io:format("runs ~s~n", [code:root_dir()]), halt().' && rebar3 compile && echo "built it"
T
  chmod 755 $dir/build
  git init -q -b main $dir
  git -C $dir add -A
  git -C $dir -c user.name=t -c user.email=t@example.com commit -q -m first
  git config --system "url.file://$dir.insteadOf" https://github.com/acme/app.git
  git config --system --add "url.file://$dir.insteadOf" https://github.com/acme/app
}

# Another app: a program of another user on a port of this machine, a file that everyone may read,
# and programs in /usr/local that have the names of ours.
neighbour() {
  useradd --system neighbour
  mkdir -p /srv/neighbour /neighbour
  echo private | tee /srv/neighbour/file >/neighbour/file
  printf '#!/bin/sh\necho the one of the server\n' | tee /usr/local/bin/node >/usr/local/bin/erl
  chmod 755 /usr/local/bin/node /usr/local/bin/erl
  cat >/etc/systemd/system/neighbour.service <<'T'
[Service]
User=neighbour
WorkingDirectory=/srv/neighbour
ExecStart=/usr/bin/python3 -m http.server --bind 127.0.0.1 8630
[Install]
WantedBy=multi-user.target
T
  # What Docker, or a proxy before it, answers on its port.
  echo '{"Config":{"Env":["PASSWORD=x"]}}' >/srv/neighbour/version
  sed 's/8630/2375/' /etc/systemd/system/neighbour.service >/etc/systemd/system/neighbour-docker.service
  systemctl enable -q --now neighbour neighbour-docker
}

# Tools that the server has for itself, from packages: Ubuntu's Rust and `just`, and one that says to be
# the Erlang which Beamtalk's script takes away.
own_tools() {
  local dir=/tmp/own name
  DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends rustc cargo just
  mkdir -p $dir/DEBIAN $dir/usr/bin
  printf 'Package: esl-erlang\nVersion: 1\nArchitecture: all\nMaintainer: n\nDescription: made up\n' >$dir/DEBIAN/control
  for name in erl mise node cargo-nextest cargo-binstall; do
    printf '#!/bin/sh\necho the one of the server\n' >$dir/usr/bin/$name
    chmod 755 $dir/usr/bin/$name
  done
  dpkg-deb --build $dir /tmp/own.deb
  dpkg -i /tmp/own.deb
}

agents_have_their_own() {
  as_agent 'for name in rustup rustc cargo cargo-nextest cargo-binstall just; do
      [ "$(command -v $name)" = "$HOME/.cargo/bin/$name" ] || { echo "$name: $(command -v $name)"; exit 1; }
    done
    cd /tmp && cargo --version && cargo nextest --version && just --version &&
      for name in erl mise; do [ "$(readlink -f "$(command -v $name)")" = /usr/local/bin/mise ] || { echo "$name isn'"'"'t"; exit 1; }; done'
}

stopped_in_rust() { # a setup that ended while rustup got the first Rust: its commands are there, no Rust is
  rm -rf /srv/factory/home/.rustup /var/lib/factory-server/tools
  factory-server --yes setup && agents_have_their_own
}

# What isn't the factory's, to compare: packages with their versions, package sources, units, users.
state() {
  { cat /var/lib/factory-server/packages 2>/dev/null || true; dpkg-query -W; } | awk 'NF == 1 { ours[$1]; next } !($1 in ours)'
  find /usr/local /etc/apt /etc/profile.d ! -type d -printf '%M %u %s %p %l\n' | grep -v factory | sort
  systemctl list-unit-files --no-legend | grep -v 'factory\|run-\|snap\|session-' | awk '{ print $1, $2 }'
  cut -d: -f1 /etc/passwd /etc/group | grep -v factory
  nft list ruleset 2>/dev/null | grep '^table' | grep -v factory || true
  systemctl show -p MainPID neighbour
}

as_agent() { factory-server run sh -c "$1"; }
reach() { as_agent "curl -sS -m 5 -o /dev/null http://$1/"; }

built() { # task; its check built the project, with the installed Erlang
  local output
  output=$(jq -r 'select(.kind == "CheckEnded") | .data.output' "$JOURNAL/$1.jsonl")
  echo "$output"
  grep -qx "built it" <<<"$output" && ! grep -q "/opt/factory" <<<"$output"
}

agent() { # stands before the real one on the PATH
  { sed -n 1p $CHECKOUT/test/fixtures/slow_claude.sh
    echo "FAKE_LOG=$LOG"
    # shellcheck disable=SC2016
    echo '[ "$CLAUDE_CODE_OAUTH_TOKEN" = "'$PLANTED'" ] && echo "0 token 0 -" >>"$FAKE_LOG"'
    # shellcheck disable=SC2016
    echo 'echo "0 erl 0 $(command -v erl)" >>"$FAKE_LOG"'
    sed 1d $CHECKOUT/test/fixtures/slow_claude.sh; } >/srv/factory/home/.cargo/bin/claude
  chmod 755 /srv/factory/home/.cargo/bin/claude
}

# Another app on this machine, not in Docker, sends 3 MB to a slow one elsewhere, and closes the connection
# before all is gone. The machine elsewhere is a network namespace.
whole_download() {
  local result=0
  ip netns add elsewhere
  ip link add outside0 type veth peer name eth0 netns elsewhere
  ip addr add 192.168.77.1/24 dev outside0
  ip link set outside0 up
  ip -n elsewhere addr add 192.168.77.2/24 dev eth0
  ip -n elsewhere link set eth0 up
  runuser -u neighbour -- timeout 60 python3 -c 'import socket
s = socket.create_server(("192.168.77.1", 8050))
c, _ = s.accept()
c.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8000000)
c.recv(1)
c.setblocking(False)
size = c.send(b"x" * 3000000)
c.close()
print("sent", size)
assert size > 500000' &
  sleep 1
  ip netns exec elsewhere timeout 40 python3 -c 'import socket, time
c = socket.create_connection(("192.168.77.1", 8050))
c.settimeout(10)
c.send(b"x")
time.sleep(1)
got = 0
while data := c.recv(65536): got += len(data)
print("got", got)
assert got > 500000' || result=1
  wait $! || result=1
  # What the machine itself refuses, it refuses at once.
  ip netns exec elsewhere timeout 2 bash -c '! exec 3<>/dev/tcp/192.168.77.1/9' || result=1
  ip netns del elsewhere
  return $result
}

smaller_limit() { # two answers with yes, in a terminal: the smaller limit, and to go on
  sed -i 's/^MEMORY_GB=.*/MEMORY_GB=999/' /etc/factory/server.conf
  script -qec "factory-server setup" /dev/null <<<$'y\ny' || return 1
  grep -qx 'MEMORY_GB=[4-9]' /etc/factory/server.conf || return 1
  grep -qx FACTORY_MAX_RUNS=1 /etc/factory/factory.env || return 1
  sed -i 's/^MEMORY_GB=.*/MEMORY_GB=16/' /etc/factory/server.conf
  sed -i 's/^FACTORY_MAX_RUNS=.*/FACTORY_MAX_RUNS=2/' /etc/factory/factory.env
  factory-server --yes setup
}

# As Ubuntu's automatic updates do, until `check` has heard that somebody waits, for at most 5 minutes.
hold_packages() {
  python3 -c 'import fcntl, time
lock = open("/var/lib/dpkg/lock-frontend", "w")
fcntl.lockf(lock, fcntl.LOCK_EX)
for _ in range(300):
    time.sleep(1)
    if "Another program is changing packages" in open("/tmp/said", errors="replace").read(): break'
}

refuses_docker() {
  local result=0 made=
  getent group docker >/dev/null || { groupadd docker; made=yes; }
  gpasswd -a factory docker
  if factory-server prepare; then result=1; fi
  gpasswd -d factory docker
  [ -z "$made" ] || groupdel docker
  return $result
}

first() {
  local before was pid file
  apt-get install -y -q python3 nftables >/dev/null 2>&1
  repositories
  neighbour
  own_tools >/tmp/own.log 2>&1 || { tail /tmp/own.log; exit 1; }
  echo "== look"
  state >/root/state.before
  check "look" $TEST/factory/server/factory-server look
  cat /tmp/said
  check "it changed nothing" diff /root/state.before <(state)
  echo "== setup"
  $TEST/factory/server/factory-server --yes setup >/tmp/setup.log 2>&1 || { tail -60 /tmp/setup.log; journalctl -u 'factory*' -o cat | tail -30; exit 1; }
  check "the service runs and answers" answers
  check "the agent's real program starts as the user" factory-server run claude --version
  check "the tools are there" as_agent "cd /tmp && erl -noshell -eval 'halt().' && just --version && gh --version && node -e 0"

  check "they are the agents' own, whatever the server has" agents_have_their_own
  check "the server's own are as they were" dpkg -V rustc cargo just esl-erlang
  check "a setup that stopped at Rust goes on" stopped_in_rust

  echo "== the neighbour"
  check "nothing of the server was changed" diff /root/state.before <(state)
  check "it still answers" curl -fsS http://127.0.0.1:8630/
  check "an agent can't reach it" not reach 127.0.0.1:8630
  check "Docker's port answers others" curl -fsS http://127.0.0.1:2375/version
  check "an agent can't reach it, also right after its start" sh -c 'systemctl restart neighbour-docker; sleep 1
    curl -fsS http://127.0.0.1:2375/version && ! factory-server run curl -sS -m 5 http://127.0.0.1:2375/version'
  check "nor does it see what one listens to later" sh -c 'systemd-run -q --unit later -p User=neighbour python3 -m http.server --bind 127.0.0.1 2376
    sleep 1; curl -fsS http://127.0.0.1:2376/ && ! runuser -u factory -- curl -sS -m 5 http://127.0.0.1:2376/; s=$?; systemctl stop later; exit $s'
  check "an agent reaches the internet" as_agent "curl -sS -m 20 -o /dev/null https://github.com"
  check "another app's download arrives as a whole" whole_download
  check "the look before a start is quick" timeout 6 factory-server prepare
  check "an agent doesn't see its files" as_agent "! ls /srv/neighbour && ! ls /neighbour"
  check "nor its programs" as_agent "! ps -eo user | grep -q neighbour"
  check "an agent reaches a program of its own" as_agent "python3 -m http.server --bind 127.0.0.1 18099 >/dev/null 2>&1 & sleep 1; curl -sS -o /dev/null http://127.0.0.1:18099/; s=\$?; kill \$!; exit \$s"
  check "by the server's name too" as_agent "python3 -m http.server --bind 0.0.0.0 18098 >/dev/null 2>&1 & sleep 1; curl -sS -m 5 -o /dev/null http://\$(uname -n):18098/; s=\$?; kill \$!; exit \$s"
  check "a user in the group docker is refused" refuses_docker
  check "\`willow\` and \`factory\` are one command" cmp <(willow status --json | jq 'keys') <(factory status --json | jq 'keys')
  check "a second setup is quick and changes nothing" timeout 90 factory-server --yes setup
  check "too high a limit of memory is asked about" smaller_limit
  check "the trial of the sign-in asks before it installs anything" grep -q "Do that now? Run it in a terminal" <(factory-server try-sign-in tools 2>&1 </dev/null)
  check "agents can't change what runs" not runuser -u factory -- touch /opt/factory/current/x

  echo "== keys"
  agent
  erlang_project
  echo $PLANTED | factory-server keys CLAUDE_CODE_OAUTH_TOKEN >/tmp/keys.log 2>&1
  check "a key isn't shown" not grep -q planted /tmp/keys.log
  check "only root can read the file" [ "$(stat -c '%U %a' /etc/factory/keys.env)" = "root 600" ]
  check "systemctl doesn't show the key" not grep -q planted <(systemctl show factory)
  check "a key with a space in it is refused" not factory-server keys GH_TOKEN <<<"a b"
  add_tasks t-1 g-1 g-2 g-3 g-4 c-1 e-1
  systemctl restart factory
  check "a task runs to its end" soon is t-1 TaskCompleted
  check "the agent got the key" grep -q token $LOG
  check "a check builds a project in Erlang" soon built e-1
  built e-1 | sed 's/^/      /'
  check "and its task runs to its end" soon is e-1 TaskCompleted
  check "agents find the installed Erlang too" not grep -q " erl 0 \(/opt/factory\|$\)" $LOG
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
  # A start joins a run that the timer has begun, and that one may have read the settings already.
  systemctl stop factory-watch.timer factory-watch.service
  echo DISK_PERCENT=1 >>/etc/factory/server.conf
  systemctl start factory-watch
  check "a full disk is a problem in status" says "% full"
  check "and is told at the login" grep -q "% full" <(/etc/update-motd.d/60-factory)
  sed -i /DISK_PERCENT/d /etc/factory/server.conf
  systemctl start factory-watch
  check "the warning goes by itself" not says "% full"
  systemctl start factory-watch.timer

  echo "== copies of the backups"
  mkdir -p /mnt/share
  mount -t tmpfs share /mnt/share
  check "backup-to" factory-server --yes backup-to /mnt/share
  check "all are there" diff <(ls /var/backups/factory) <(ls /mnt/share)
  umount /mnt/share
  check "a backup without the share" factory-server backup
  check "writes nothing into the empty directory" [ -z "$(ls -A /mnt/share)" ]
  check "and is a problem in status" says "copied"
  check "a directory on the same disk is refused" not factory-server --yes backup-to /mnt/share
  mount -t tmpfs share /mnt/share
  touch /mnt/share/.factory-backups
  check "once it is back" factory-server backup
  check "it gets what it missed" diff <(ls /var/backups/factory) <(ls /mnt/share)
  check "and the warning goes" not says "copied"

  echo "== tailscale serve"
  tailscale_double
  check "remote" factory-server --yes remote
  check "it leaves the entry of the other app" grep -qx "443 http://127.0.0.1:3000" /tmp/serve
  check "and takes another port" grep -qx "8443 http://127.0.0.1:8632" /tmp/serve
  check "the login is let in" remote_answers ann@example.com 200
  check "another isn't" remote_answers bob@example.com 403
  check "phone" factory-server phone
  check "only root can read its key" [ "$(stat -c '%U %a' /etc/factory/keys.env)" = "root 600" ]
  check "the service can use it" phones_are_ready
  check "once more keeps it" same_phone_key factory-server phone
  check "and the other keys are there still" grep -q '^CLAUDE_CODE_OAUTH_TOKEN=' /etc/factory/keys.env
  check "phone off" factory-server phone off
  check "the key is gone" not grep -q FACTORY_PHONE_KEY /etc/factory/keys.env
  check "remote off" factory-server remote off
  check "only the other app's entry is left" [ "$(cat /tmp/serve)" = "443 http://127.0.0.1:3000" ]
  rm /usr/local/bin/tailscale

  echo "== stop"
  check "a stop is clean" systemctl stop factory
  check "systemd saw no failure" [ "$(systemctl show -p Result --value factory)" = success ]
  check "nothing of the user is left" not pgrep -u factory
  systemctl start factory
}

# It only remembers what it was told. A real one needs an account.
tailscale_double() {
  echo "443 http://127.0.0.1:3000" >/tmp/serve
  cat >/usr/local/bin/tailscale <<'T'
#!/bin/bash
case "$*" in
  status) ;;
  "status --json") echo '{"Self":{"DNSName":"server.example.ts.net.","UserID":42},"User":{"42":{"LoginName":"ann@example.com"}}}' ;;
  "serve status --json")
    jq -Rn '[inputs | split(" ")] | {TCP: (map({(.[0]): {HTTPS: true}}) | add),
      Web: (map({("server.example.ts.net:" + .[0]): {Handlers: {"/": {Proxy: .[1]}}}}) | add)}' </tmp/serve ;;
  "serve --bg --https="*) port=${3#--https=}; echo "$port $4" >>/tmp/serve ;;
  "serve --https="*" off") port=${2#--https=}; sed -i "/^$port /d" /tmp/serve ;;
  *) echo "the double doesn't know: $*" >&2; exit 1 ;;
esac
T
  chmod 755 /usr/local/bin/tailscale
}

remote_answers() { # login, status
  [ "$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: server.example.ts.net:8443' -H "Tailscale-User-Login: $1" http://127.0.0.1:8632/)" = "$2" ]
}

scripts_load() { # each script of a live page, on both ports
  local names name
  names=$(curl -fsS http://127.0.0.1:8631/ | grep -o '/live/[^"]*\.js' | sort -u)
  [ -n "$names" ] || return 1
  for name in $names; do
    curl -fsS -o /dev/null "http://127.0.0.1:8631$name" || return 1
    curl -fsS -o /dev/null -H 'Host: server.example.ts.net:8443' -H 'Tailscale-User-Login: ann@example.com' \
      "http://127.0.0.1:8632$name" || return 1
  done
}

phones_are_ready() {
  curl -fsS http://127.0.0.1:8632/api/phones -H 'Host: server.example.ts.net:8443' -H 'Tailscale-User-Login: ann@example.com' |
    jq -e '.ready and .problem == null and .address == "https://server.example.ts.net:8443/phone"'
}

same_phone_key() { # command...
  local before
  before=$(grep '^FACTORY_PHONE_KEY=' /etc/factory/keys.env)
  "$@" && [ "$before" = "$(grep '^FACTORY_PHONE_KEY=' /etc/factory/keys.env)" ]
}

# What stays on is for the browser, which comes next.
pages() {
  echo "== live pages"
  # An agent can write there, so nothing of it may reach a browser.
  mkdir -p /srv/factory/data/live
  cp -r $CHECKOUT/live/priv /srv/factory/data/live/assets
  echo "alert(1)" | tee /srv/factory/data/live/assets/*.js >/dev/null
  tailscale_double
  check "remote" factory-server --yes remote
  check "the scripts of a page are there" scripts_load
}

last_part() {
  check "remote off" factory-server remote off
  rm /usr/local/bin/tailscale
  echo "== uninstall"
  local packages
  packages=$(sort -u /var/lib/factory-server/packages)
  : >/tmp/said
  hold_packages &
  sleep 1
  check "uninstall" factory-server --yes uninstall
  cp /tmp/said /tmp/uninstalled # as the next check writes to it
  check "it waited for another program that changed packages" grep "Another program is changing packages: python3" /tmp/uninstalled
  check "no user, program or directory is left" not sh -c \
    'id factory || id factory-build || pgrep -f ^/opt/factory/ || ls -d /opt/factory /etc/factory /srv/factory /var/lib/factory-server'
  check "no command is left" not sh -c 'ls -d /usr/local/bin/willow || ls -d /usr/local/bin/factory'
  check "no unit and no rule either" not sh -c 'systemctl list-unit-files | grep factory | grep -v factory-reset || nft list ruleset | grep factory'
  check "its packages are gone" not grep -qxFf <(echo "$packages") <(dpkg-query -W -f='${binary:Package}\n')
  check "all else is as before" diff <(grep -v MainPID /root/state.before) <(state | grep -v MainPID)
  check "a backup is left" sh -c 'ls /var/backups/factory/*.tar.gz'
  check "the neighbour still answers" curl -fsS http://127.0.0.1:8630/
}

second() {
  echo "== after a reboot"
  check "the service is there by itself" soon answers
  check "the neighbour too, and is out of reach" not reach 127.0.0.1:8630
  check "the open task still waits" is g-4 GateOpened
  check "it takes the answer" answer g-4
  check "and goes on to its end" soon is g-4 TaskCompleted
  check "the timers are set" [ "$(systemctl is-active factory-nightly.timer factory-watch.timer | sort -u)" = active ]
}

case "${1:-}" in
  '') outside ;;
  inside)
    case "$2" in first | second | pages) "$2" ;; last) last_part ;; esac
    exit $wrong
    ;;
  *) sed -n '5,15s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac
