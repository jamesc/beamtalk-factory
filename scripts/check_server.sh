#!/usr/bin/env bash
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Sets up a server with server/willow-server, and does to it what happens to one: a kill, a
# reboot, an update, one that doesn't start, a definition that is refused, going back, a backup and
# its restore, a disk that is full, and at the end the uninstalling. Another app is there before, and
# has to stay as it was, and out of the agents' reach. The server is a container with systemd, and the agent is
# test/fixtures/slow_claude.sh. The tools are the real ones, so it needs the internet.
#
# usage: scripts/check_server.sh          needs docker, and removes its container at the end
#                                         UBUNTU=26.04 takes that version instead of 24.04
#        scripts/check_server.sh moved    the same for a server from before the names changed from `factory` to
#                                         `willow`: its update, which is ended after each step
#        scripts/check_server.sh later    and for one that had an update after a change by hand, which it goes back to
#        scripts/check_server.sh inside <part>     what runs in the container, as root
set -euo pipefail
umask 022

NAME=willow-server-check
# Commits with the older names: one from before a release found its scripts and a task its Erlang, and the
# last. Once Beamtalk's newest build can't build them any more, no server has them either, and `moved`
# and `later` can go.
EARLIER=49c5f8374fecce9c55f9fb8b018d9346ba114f90
LATER=878dd6eca7cf1c2617c575c17c530ae89ebc5b35
N=willow
case "${1:-} ${2:-}" in moved* | later* | "inside moved"* | "inside later"*) N=factory ;; esac
CHECKOUT=/checkout
TEST=/srv/test
JOURNAL=/srv/$N/data/journal
LOG=/srv/$N/data/agents.log
PLANTED=sk-ant-oat01-planted-key

outside() {
  local here part parts=("$@")
  here=$(cd "$(dirname "$0")/.." && pwd)
  # The checkout of a workflow has only the newest commit.
  [ $N = willow ] || git -C "$here" cat-file -e $EARLIER 2>/dev/null || git -C "$here" fetch -q --depth 1 origin $EARLIER $LATER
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
  for part in "${parts[@]}"; do
    case $part in
      reboot) docker restart $NAME >/dev/null ;;
      # It has a container of its own, as the server's packages are compared at the end.
      browser)
        docker run --rm --network container:$NAME -v "$here/scripts:/scripts:ro" -e NODE_PATH=/tmp/node_modules \
          mcr.microsoft.com/playwright:v1.63.0-noble sh -ec 'npm install --silent --prefix /tmp playwright@1.63.0
            node /scripts/check_server_page.js 8631 8632 https://server.example.ts.net:8443 ann@example.com'
        ;;
      *) docker exec $NAME $CHECKOUT/scripts/check_server.sh inside "$part" ;;
    esac
  done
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
at() { basename "$(readlink /opt/willow/"$1")"; }
main_pid() { systemctl show -p MainPID --value willow; }
answers() { curl -fsS http://127.0.0.1:8631/api/service; }
says() { willow status | tr -s ' \n' ' ' | grep -q "$1"; }

add_tasks() { # as a service finds them at its start
  JOURNAL=$JOURNAL PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$CHECKOUT/scripts python3 - "$@" <<'P'
import json, os, sys, time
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
    with open(f"{os.environ['JOURNAL']}/{task}.jsonl", "w") as out:
        out.write(json.dumps(event) + "\n")
P
  chown --reference=$JOURNAL $JOURNAL/*.jsonl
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
  mkdir -p /etc/$N
  cat >/etc/$N/server.conf <<T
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
  local dir=/srv/$N/app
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
  rm -rf /srv/willow/home/.rustup /var/lib/willow-server/tools
  willow-server --yes setup && agents_have_their_own
}

# What isn't the factory's, to compare: packages with their versions, package sources, units, users.
state() {
  { cat /var/lib/$N-server/packages 2>/dev/null || true; dpkg-query -W; } | awk 'NF == 1 { ours[$1]; next } !($1 in ours)'
  find /usr/local /etc/apt /etc/profile.d ! -type d -printf '%M %u %s %p %l\n' | grep -v "factory\|willow" | sort
  systemctl list-unit-files --no-legend | grep -v 'factory\|willow\|run-\|snap\|session-' | awk '{ print $1, $2 }'
  cut -d: -f1 /etc/passwd /etc/group | grep -v "factory\|willow"
  nft list ruleset 2>/dev/null | grep '^table' | grep -v "factory\|willow" || true
  systemctl show -p MainPID neighbour
}

as_agent() { $N-server run sh -c "$1"; }
reach() { as_agent "curl -sS -m 5 -o /dev/null http://$1/"; }

builds() { # task; its check built the project
  jq -r 'select(.kind == "CheckEnded") | .data.output' "$JOURNAL/$1.jsonl" | grep -x "built it"
}

built() { # task; the same, with the installed Erlang
  local output
  output=$(jq -r 'select(.kind == "CheckEnded") | .data.output' "$JOURNAL/$1.jsonl")
  echo "$output"
  grep -qx "built it" <<<"$output" && ! grep -q "/opt/\(factory\|willow\)/" <<<"$output"
}

agent() { # stands before the real one on the PATH
  { sed -n 1p $CHECKOUT/test/fixtures/slow_claude.sh
    echo "FAKE_LOG=$LOG"
    # shellcheck disable=SC2016
    echo '[ "$CLAUDE_CODE_OAUTH_TOKEN" = "'$PLANTED'" ] && echo "0 token 0 -" >>"$FAKE_LOG"'
    # shellcheck disable=SC2016
    echo 'echo "0 erl 0 $(command -v erl)" >>"$FAKE_LOG"'
    sed 1d $CHECKOUT/test/fixtures/slow_claude.sh; } >/srv/$N/home/.cargo/bin/claude
  chmod 755 /srv/$N/home/.cargo/bin/claude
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
  sed -i 's/^MEMORY_GB=.*/MEMORY_GB=999/' /etc/willow/server.conf
  script -qec "willow-server setup" /dev/null <<<$'y\ny' || return 1
  grep -qx 'MEMORY_GB=[4-9]' /etc/willow/server.conf || return 1
  grep -qx FACTORY_MAX_RUNS=1 /etc/willow/factory.env || return 1
  sed -i 's/^MEMORY_GB=.*/MEMORY_GB=16/' /etc/willow/server.conf
  sed -i 's/^FACTORY_MAX_RUNS=.*/FACTORY_MAX_RUNS=2/' /etc/willow/factory.env
  willow-server --yes setup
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
  gpasswd -a willow docker
  if willow-server prepare; then result=1; fi
  gpasswd -d willow docker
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
  check "look" $TEST/factory/server/willow-server look
  cat /tmp/said
  check "it changed nothing" diff /root/state.before <(state)
  echo "== setup"
  $TEST/factory/server/willow-server --yes setup >/tmp/setup.log 2>&1 || { tail -60 /tmp/setup.log; journalctl -u 'willow*' -o cat | tail -30; exit 1; }
  check "the service runs and answers" answers
  check "the agent's real program starts as the user" willow-server run claude --version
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
    curl -fsS http://127.0.0.1:2375/version && ! willow-server run curl -sS -m 5 http://127.0.0.1:2375/version'
  check "nor does it see what one listens to later" sh -c 'systemd-run -q --unit later -p User=neighbour python3 -m http.server --bind 127.0.0.1 2376
    sleep 1; curl -fsS http://127.0.0.1:2376/ && ! runuser -u willow -- curl -sS -m 5 http://127.0.0.1:2376/; s=$?; systemctl stop later; exit $s'
  check "an agent reaches the internet" as_agent "curl -sS -m 20 -o /dev/null https://github.com"
  check "another app's download arrives as a whole" whole_download
  # Whether this container lets it, depends on the machine around it. It is said in either case.
  check "the sandbox is looked at" sh -c 'willow-server check | grep -E "^sandbox      (works, for|can.t start: .)"'
  check "the look before a start is quick" timeout 6 willow-server prepare
  check "an agent doesn't see its files" as_agent "! ls /srv/neighbour && ! ls /neighbour"
  check "nor its programs" as_agent "! ps -eo user | grep -q neighbour"
  check "an agent reaches a program of its own" as_agent "python3 -m http.server --bind 127.0.0.1 18099 >/dev/null 2>&1 & sleep 1; curl -sS -o /dev/null http://127.0.0.1:18099/; s=\$?; kill \$!; exit \$s"
  check "by the server's name too" as_agent "python3 -m http.server --bind 0.0.0.0 18098 >/dev/null 2>&1 & sleep 1; curl -sS -m 5 -o /dev/null http://\$(uname -n):18098/; s=\$?; kill \$!; exit \$s"
  check "a user in the group docker is refused" refuses_docker
  check "\`willow\` and \`factory\` are one command" cmp <(willow status --json | jq 'keys') <(factory status --json | jq 'keys')
  check "a second setup is quick and changes nothing" timeout 90 willow-server --yes setup
  check "too high a limit of memory is asked about" smaller_limit
  check "the trial of the sign-in asks before it installs anything" grep -q "Do that now? Run it in a terminal" <(willow-server try-sign-in tools 2>&1 </dev/null)
  check "agents can't change what runs" not runuser -u willow -- touch /opt/willow/current/x

  echo "== keys"
  agent
  erlang_project
  echo $PLANTED | willow-server keys CLAUDE_CODE_OAUTH_TOKEN >/tmp/keys.log 2>&1
  check "a key isn't shown" not grep -q planted /tmp/keys.log
  check "only root can read the file" [ "$(stat -c '%U %a' /etc/willow/keys.env)" = "root 600" ]
  check "systemctl doesn't show the key" not grep -q planted <(systemctl show willow)
  check "a key with a space in it is refused" not willow-server keys GH_TOKEN <<<"a b"
  add_tasks t-1 g-1 g-2 g-3 g-4 c-1 e-1
  systemctl restart willow
  check "a task runs to its end" soon is t-1 TaskCompleted
  check "the agent got the key" grep -q token $LOG
  check "a check builds a project in Erlang" soon built e-1
  built e-1 | sed 's/^/      /'
  check "and its task runs to its end" soon is e-1 TaskCompleted
  check "agents find the installed Erlang too" not grep -q " erl 0 \(/opt/willow/\|/opt/factory/\|$\)" $LOG
  for task in g-1 g-2 g-3 g-4; do check "$task waits at its gate" soon is $task GateOpened; done

  echo "== kill -9"
  soon grep -q "route-one:1 .* c-1" $LOG
  was=$(pgrep -u willow -f 'bin/claude' | head -1)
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
  check "update" willow-server --yes update
  check "both are newer" not grep -q "$(at current)\|$(at definition)" <<<"$before"
  check "a task that was open still waits" soon is g-2 GateOpened
  was="$(at current) $(at definition)"
  check "back" willow-server --yes back
  check "both are as before" [ "$(at current) $(at definition)" = "$before" ]
  check "back once more" willow-server --yes back
  check "both are the newer ones" [ "$(at current) $(at definition)" = "$was" ]
  check "the open task takes its answer" answer g-2
  check "and goes on to its end" soon is g-2 TaskCompleted

  echo "== what can't work"
  sed -i 's|^ExecStart=.*|ExecStart=/bin/false|' $TEST/factory/server/willow.service
  commit factory "Doesn't start"
  check "an update that doesn't start fails" not willow-server --yes update
  check "the one before runs again" [ "$(at current)" = "${was% *}" ]
  check "and answers" answers
  git -C $TEST/factory reset -q --hard HEAD~1
  printf -- '---\nworkerRole: nobody\n---\nx\n' >$TEST/definition/factory/workers/foreman/worker.md
  commit definition "Refused"
  check "an update to a refused definition fails" not willow-server --yes update
  check "the one before counts again" [ "$(at definition)" = "${was#* }" ]
  check "status finds nothing wrong with it" soon not says "definition in"
  git -C $TEST/definition reset -q --hard HEAD~1

  echo "== backup and restore"
  check "backup" willow-server backup
  file=$(find /var/backups/willow -name '*.tar.gz' | sort | tail -1)
  check "it holds no key" not grep -q planted <(tar -xzOf "$file")
  answer g-3 >/dev/null
  check "a task ends after the backup" soon is g-3 TaskCompleted
  check "restore" willow-server --yes restore "$file"
  check "the task is as it was in the backup" is g-3 GateOpened
  check "the history before it is kept" grep -q TaskCompleted /srv/willow/data/before-restore-*/journal/g-3.jsonl
  check "the task takes its answer again" answer g-3
  check "and goes on to its end" soon is g-3 TaskCompleted

  echo "== what the timers do"
  echo KEEP_DAYS=0 >>/etc/willow/server.conf
  check "the nightly run" systemctl start willow-nightly
  check "it removed a task that was over" [ ! -e $JOURNAL/t-1.jsonl ]
  check "and left an open one" [ -e $JOURNAL/g-4.jsonl ]
  # A start joins a run that the timer has begun, and that one may have read the settings already.
  systemctl stop willow-watch.timer willow-watch.service
  echo DISK_PERCENT=1 >>/etc/willow/server.conf
  systemctl start willow-watch
  check "a full disk is a problem in status" says "% full"
  check "and is told at the login" grep -q "% full" <(/etc/update-motd.d/60-willow)
  sed -i /DISK_PERCENT/d /etc/willow/server.conf
  systemctl start willow-watch
  check "the warning goes by itself" not says "% full"
  systemctl start willow-watch.timer

  echo "== copies of the backups"
  mkdir -p /mnt/share
  mount -t tmpfs share /mnt/share
  check "backup-to" willow-server --yes backup-to /mnt/share
  check "all are there" diff <(ls /var/backups/willow) <(ls /mnt/share)
  umount /mnt/share
  check "a backup without the share" willow-server backup
  check "writes nothing into the empty directory" [ -z "$(ls -A /mnt/share)" ]
  check "and is a problem in status" says "copied"
  check "a directory on the same disk is refused" not willow-server --yes backup-to /mnt/share
  mount -t tmpfs share /mnt/share
  touch /mnt/share/.willow-backups
  check "once it is back" willow-server backup
  check "it gets what it missed" diff <(ls /var/backups/willow) <(ls /mnt/share)
  check "and the warning goes" not says "copied"

  echo "== tailscale serve"
  tailscale_double
  check "remote" willow-server --yes remote
  check "it leaves the entry of the other app" grep -qx "443 http://127.0.0.1:3000" /root/serve
  check "and takes another port" grep -qx "8443 http://127.0.0.1:8632" /root/serve
  check "the login is let in" remote_answers ann@example.com 200
  check "another isn't" remote_answers bob@example.com 403
  check "phone" willow-server phone
  check "only root can read its key" [ "$(stat -c '%U %a' /etc/willow/keys.env)" = "root 600" ]
  check "the service can use it" phones_are_ready
  check "once more keeps it" same_phone_key willow-server phone
  check "and the other keys are there still" grep -q '^CLAUDE_CODE_OAUTH_TOKEN=' /etc/willow/keys.env
  check "phone off" willow-server phone off
  check "the key is gone" not grep -q FACTORY_PHONE_KEY /etc/willow/keys.env
  check "remote off" willow-server remote off
  check "only the other app's entry is left" [ "$(cat /root/serve)" = "443 http://127.0.0.1:3000" ]
  rm /usr/local/bin/tailscale

  echo "== stop"
  check "a stop is clean" systemctl stop willow
  check "systemd saw no failure" [ "$(systemctl show -p Result --value willow)" = success ]
  check "nothing of the user is left" not pgrep -u willow
  systemctl start willow
}

# It only remembers what it was told. A real one needs an account.
tailscale_double() {
  echo "443 http://127.0.0.1:3000" >/root/serve
  cat >/usr/local/bin/tailscale <<'T'
#!/bin/bash
case "$*" in
  status) ;;
  "status --json") echo '{"Self":{"DNSName":"server.example.ts.net.","UserID":42},"User":{"42":{"LoginName":"ann@example.com"}}}' ;;
  "serve status --json")
    jq -Rn '[inputs | split(" ")] | {TCP: (map({(.[0]): {HTTPS: true}}) | add),
      Web: (map({("server.example.ts.net:" + .[0]): {Handlers: {"/": {Proxy: .[1]}}}}) | add)}' </root/serve ;;
  "serve --bg --https="*) port=${3#--https=}; echo "$port $4" >>/root/serve ;;
  "serve --https="*" off") port=${2#--https=}; sed -i "/^$port /d" /root/serve ;;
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
  before=$(grep '^FACTORY_PHONE_KEY=' /etc/willow/keys.env)
  "$@" && [ "$before" = "$(grep '^FACTORY_PHONE_KEY=' /etc/willow/keys.env)" ]
}

# What stays on is for the browser, which comes next.
pages() {
  echo "== live pages"
  # An agent can write there, so nothing of it may reach a browser.
  mkdir -p /srv/willow/data/live
  cp -r $CHECKOUT/live/priv /srv/willow/data/live/assets
  echo "alert(1)" | tee /srv/willow/data/live/assets/*.js >/dev/null
  tailscale_double
  check "remote" willow-server --yes remote
  check "the scripts of a page are there" scripts_load
}

# --- A server that has the older names ---

VAPID='{"endpoint":"https://fcm.googleapis.com/fcm/send/check","keys":{"p256dh":"POINT","auth":"AAAAAAAAAAAAAAAAAAAAAA"}}'

# What has to be the same after the move, to compare: what it says, its number of owner and group, and its rights.
kept() {
  local file dir=/srv/factory
  for file in /etc/factory/{keys.env,factory.env,server.conf,permissions.yaml} $dir/data/{phones.json,journal/t-1.jsonl} \
    $dir/home/.claude/projects/-srv-factory-data-workspaces-x/s.jsonl $dir/home/.claude/.credentials.json; do
    sha256sum <"$file"
    stat -c '%n %u %g %a' "$file"
  done
  for file in $(</root/by-hand); do
    sha256sum <"$file"
    stat -c '%n %u %g %a' "$file"
  done
  find $dir/data $dir/home ! -uid "$(stat -c %u $dir/data)"
  stat -c '%n %u %g %a %Y' /root/secret /root
  sha256sum </root/secret
  cat /root/serve
  as_agent 'pwd -P; cd /srv/factory/data/workspaces/x && pwd -P && git status --porcelain --branch && git rev-parse --git-dir && claude-session' 2>/dev/null
}

# What was changed by hand on a server before an update brought it: a task gets the installed Erlang and the
# service its own, by where they are, and the scripts of the live pages lie where the service starts.
by_hand() {
  local bin name
  bin=$(echo /opt/factory/versions/"$(basename "$(readlink /opt/factory/current)")"/erts-*/bin)
  mkdir "$bin/own"
  for name in erl erlc escript; do
    mv "$bin/$name" "$bin/own/"
    cat >"$bin/$name" <<'T'
#!/bin/sh
name=${0##*/} dir=${0%/*}
case "$PWD" in
  / | /srv/factory/data | /opt/factory/*)
    [ "$name" != erl ] || { . "$dir/own/erl"; exit; }
    export ESCRIPT_EMULATOR="$dir/erl" ERLC_EMULATOR="$dir/erl"
    exec "$dir/own/$name" "$@" ;;
  *) exec "/usr/local/share/mise/shims/$name" "$@" ;;
esac
T
    chmod 755 "$bin/$name"
  done
  as_agent 'mkdir -p /srv/factory/data/live/assets'
  cp $TEST/factory/live/assets/* /srv/factory/data/live/assets/
  chown -R factory: /srv/factory/data/live
  ls "$bin"/{,own/}{erl,erlc,escript} /srv/factory/data/live/assets/*.js >/root/by-hand
}

own_erlang() { # service; it runs with the Erlang of its version, and not with the one for the tasks
  local pid
  pid=$(systemctl show -p MainPID --value "$1")
  readlink "/proc/$pid/exe"
  [[ "$(readlink "/proc/$pid/exe")" == /opt/*/versions/*/beam.smp ]]
}

earlier() {
  local link
  apt-get install -y -q python3 nftables >/dev/null 2>&1
  repositories
  # A factory from before these two doesn't start with them.
  sed -i '/^\(keys\|reads\):/d' $TEST/definition/docs/development/factory-permissions.example.yaml
  commit definition "Permissions as they were"
  git -C $TEST/factory branch newer
  git -C $TEST/factory fetch -q --depth 1 $CHECKOUT $EARLIER
  git -C $TEST/factory reset -q --hard $EARLIER
  neighbour
  state >/root/state.before
  $TEST/factory/server/factory-server --yes setup >/tmp/setup.log 2>&1 || { tail -60 /tmp/setup.log; journalctl -u 'factory*' -o cat | tail -30; exit 1; }
  echo secret >/root/secret
  chmod 600 /root/secret
  agent
  printf '%s\nghp_check\n' $PLANTED | factory-server keys CLAUDE_CODE_OAUTH_TOKEN GH_TOKEN >/dev/null
  tailscale_double
  factory-server --yes remote
  factory-server phone
  curl -fsS http://127.0.0.1:8632/api/phones -H 'Host: server.example.ts.net:8443' -H 'Tailscale-User-Login: ann@example.com' \
    -H 'Origin: https://server.example.ts.net:8443' -H 'content-type: application/json' -d "${VAPID/POINT/$(a_point)}"
  # A working copy that is a git worktree, a session, and links that lead out of the agent's folders.
  as_agent 'set -e
    mkdir -p ~/.claude/projects/-srv-factory-data-workspaces-x /srv/factory/data/workspaces
    echo session >~/.claude/projects/-srv-factory-data-workspaces-x/s.jsonl; echo sign-in >~/.claude/.credentials.json
    printf "#!/bin/sh\ncat ~/.claude/projects/\$(pwd -P | tr / -)/s.jsonl\n" >~/.cargo/bin/claude-session; chmod 755 ~/.cargo/bin/claude-session
    git init -q /srv/factory/data/repo; cd /srv/factory/data/repo
    git -c user.name=t -c user.email=t@example.com commit -q --allow-empty -m one
    git worktree add -q /srv/factory/data/workspaces/x
    echo changed >/srv/factory/data/workspaces/x/new'
  for link in data/willow data/moved home/willow home/moving tmp/willow; do
    runuser -u factory -- ln -s /root/secret /srv/factory/$link
  done
  loginctl enable-linger factory
  useradd ann
  gpasswd -a ann factory
  mkdir -p /etc/systemd/system/factory.service.d
  printf '[Service]\nEnvironment=OWNERS=change\n' >/etc/systemd/system/factory.service.d/override.conf
  by_hand
  erlang_project
  add_tasks t-1 g-1 g-2 g-3 e-1
  systemctl restart factory
  soon is t-1 TaskCompleted
  soon is g-3 GateOpened
  soon is e-1 TaskCompleted
  if [ "${1:-}" = later ]; then
    git -C $TEST/factory fetch -q --depth 1 $CHECKOUT $LATER
    git -C $TEST/factory reset -q --hard $LATER
    factory-server --yes update
  fi
  factory-server backup
  id -u factory >/root/number
  grep factory /etc/subuid | cut -d: -f2- >/root/range
  kept >/root/kept
  git -C $TEST/factory reset -q --hard newer
}

a_point() { # of the curve that phones use, as a browser writes it
  openssl ecparam -name prime256v1 -genkey -noout | openssl ec -pubout -outform DER 2>/dev/null | tail -c 65 | base64 -w0 | tr '+/' '-_' | tr -d =
}

ended() { # step, signal; the update is over there, with the status of that signal
  local status=0
  WILLOW_CHECK_END=$1 WILLOW_CHECK_SIGNAL=${2:-KILL} factory-server --yes update || status=$?
  [ $status = "${3:-137}" ]
}

# Of the old and the new service, and of a timer of each. It answers a moment before systemd calls it active.
only() { [ "$(systemctl is-active factory willow factory-watch.timer willow-watch.timer | xargs)" = "$1" ]; }

all_kept() { diff /root/kept <(kept); }

old_works() {
  systemctl restart factory && soon answers && own_erlang factory && is g-1 GateOpened && all_kept && [ ! -e /var/lib/willow-server/moved ] &&
    factory-server backup && [ "$(systemctl is-active willow)" != active ]
}

moved() {
  local step
  earlier >/root/earlier.log 2>&1 || { tail -40 /root/earlier.log; exit 1; }
  echo "== the older names"
  check "a check builds a project in Erlang" builds e-1
  check "the scripts of a page are there" scripts_load
  check "a phone is there" grep -q fcm.googleapis.com /srv/factory/data/phones.json
  check "the agent finds its working copy and its session" [ "$(tail -n 4 /root/kept | xargs)" = "## x ?? new /srv/factory/data/repo/.git/worktrees/x session" ]
  useradd willow
  check "somebody else's user \`willow\` is in the way" grep -q "the user willow" <(factory-server --yes update 2>&1)
  check "and nothing was changed" sh -c '! ls -d /opt/willow /etc/willow /srv/willow /var/lib/willow-server /var/lib/factory-server/moving'
  userdel -r willow 2>/dev/null
  echo "== the update ends in the middle"
  for step in users folder folders units; do
    check "a cut after: $step" ended $step
    check "the old service runs on" answers
    check "it starts again, and all is there" old_works
  done
  check "a cut while no service runs" ended stopped
  check "the old one starts, and all is there" old_works
  check "Ctrl-C while the new one starts" ended started INT 130
  check "the old one runs by itself" soon answers
  check "the units of before are active" [ "$(systemctl is-active factory factory-nightly.timer factory-watch.timer | sort -u)" = active ]
  check "it starts again, and all is there" old_works
  check "uninstall wants the move to be finished first" not factory-server --yes uninstall
  check "setup of before still works" factory-server --yes setup
  printf '[Service]\nExecStart=\nExecStart=/bin/false\n' >/etc/systemd/system/willow.service.d/zz.conf
  check "the new service doesn't start" not factory-server --yes update
  check "the old one runs by itself" soon answers
  rm /etc/systemd/system/willow.service.d/zz.conf
  check "it starts again, and all is there" old_works
  check "a cut when the new one has just started" ended started
}

moved_2() {
  echo "== after a reboot"
  check "the old service is there by itself" soon answers
  check "not the new one" soon only "active inactive active inactive"
  check "it starts again, and all is there" old_works
  check "a cut when the new one counts" ended moved
}

moved_3() {
  local uid version
  uid=$(cat /root/number)
  echo "== after one more reboot"
  check "the new service is there by itself" soon answers
  check "not the old one" soon only "inactive active inactive active"
  check "with its own Erlang" own_erlang willow
  check "all is there" all_kept
  check "a cut when the commands are new" ended commands
  check "a cut when the old units are gone" ended old-units
  version=$(at current)
  check "the update goes through" factory-server --yes update
  check "the service answers" soon answers
  check "with another program" not [ "$(at current)" = "$version" ]
  check "all is there" all_kept
  echo "== the new names"
  check "the users have the same numbers and the old ones are gone" sh -c \
    "[ \$(id -u willow) = $uid ] && ! id factory && ! id factory-build && ! getent group factory factory-build && id willow-build"
  check "files show the new name" [ "$(stat -c '%U %G' /srv/willow/data)" = "willow willow" ]
  check "who was in the group still is" sh -c 'id -nG ann | grep -qw willow'
  check "containers keep their numbers" [ "$(grep '^willow:' /etc/subuid | cut -d: -f2-)" = "$(cat /root/range)" ]
  check "and may run without a login" [ -e /var/lib/systemd/linger/willow ]
  check "what the owner changed in the unit counts" grep -q OWNERS=change <(systemctl show -p Environment willow)
  check "the service needs its disk" grep -q srv-factory.mount <(systemctl show -p Requires willow)
  check "folders" sh -c 'for d in /opt/willow /etc/willow /var/lib/willow-server /var/backups/willow; do [ -d $d ] && [ ! -L $d ] || exit 1; done'
  check "no unit has the old name but a link" [ "$(find /etc/systemd/system -name 'factory*' -printf '%P %l\n')" = "factory.service willow.service" ]
  check "one table in the firewall" [ "$(nft list tables | grep -c 'factory\|willow')" = 1 ]
  check "nothing is left of the move" not ls /var/lib/willow-server/moving /run/willow-move /etc/systemd/system/willow.service.d/names.conf
  check "the timers run" [ "$(systemctl is-active willow-nightly.timer willow-watch.timer | sort -u)" = active ]
  rm -f /var/lib/willow-server/said-new-name
  factory-server help >/tmp/help 2>&1 # to its end, as it notes then that it has said it
  check "the old command says the new name" grep -q "called willow-server now" /tmp/help
  check "once" not grep -q "called willow-server now" <(factory-server help 2>&1)
  check "systemctl restart factory" sh -c 'systemctl restart factory && systemctl is-active willow'
  check "an agent can't reach the neighbour" not reach 127.0.0.1:8630
  check "the dashboard is on the phone still" remote_answers ann@example.com 200
  check "both commands" cmp <(willow status --json | jq keys) <(factory status --json | jq keys)
  check "the scripts of a page are there" scripts_load
  add_tasks e-2
  systemctl restart willow
  check "a check builds a project in Erlang" soon built e-2
  check "and its task runs to its end" soon is e-2 TaskCompleted
  check "an open task takes its answer" answer g-1
  check "and goes on to its end" soon is g-1 TaskCompleted
  check "a second update has nothing to do" willow-server --yes update
  check "nor has setup" willow-server --yes setup
  check "the nightly run" systemctl start willow-nightly
  echo "== back"
  check "back" willow-server --yes back
  check "to the older program, with the new names" [ "$(at current) $(systemctl is-active willow)" = "$version active" ]
  check "with its own Erlang" own_erlang willow
  check "all is there" all_kept
  check "its command works" says "g-2"
  check "the scripts of a page are there" scripts_load
  add_tasks e-3
  systemctl restart willow
  check "a check builds a project in Erlang" soon builds e-3
  check "and its task runs to its end" soon is e-3 TaskCompleted
  check "check and backup do" sh -c 'willow-server check | grep -q "^service      runs"; willow-server backup'
  check "setup again doesn't mix them up" willow-server --yes setup
  check "an open task takes its answer" answer g-2
  check "and goes on to its end" soon is g-2 TaskCompleted
  check "back once more" willow-server --yes back
  check "to the newer one" not [ "$(at current)" = "$version" ]
  echo "== a backup from before"
  check "old and new ones are there" sh -c 'ls /var/backups/willow/factory-*.tar.gz && ls /var/backups/willow/willow-*.tar.gz'
  check "restore" willow-server --yes restore "$(find /var/backups/willow/ -name 'factory-*' | sort | head -n 1)"
  check "a task is as it was" is g-2 GateOpened
}

# The same for a server that had an update after the change by hand, so that the changed version is the one to go back to.
later() {
  local changed version
  earlier later >/root/earlier.log 2>&1 || { tail -40 /root/earlier.log; exit 1; }
  changed=$(head -n 1 /root/by-hand | cut -d/ -f5)
  version=$(basename "$(readlink /opt/factory/current)")
  echo "== the older names, one update later"
  check "another version runs" not [ "$version" = "$changed" ]
  check "it works, and all is there" old_works
  check "a cut after the folders have their names" ended folders
  check "back to the changed one" factory-server --yes back
  check "it works, and all is there" old_works
  check "and to the other one" factory-server --yes back
  check "a cut when the new names count" ended old-units
  check "the service answers" soon answers
  check "all is there" all_kept
  echo "== back before the update is done"
  check "back" willow-server --yes back
  check "to the changed one" [ "$(at current) $(systemctl is-active willow)" = "$changed active" ]
  check "with its own Erlang" own_erlang willow
  check "all is there" all_kept
  check "its command works" says "g-2"
  check "the scripts of a page are there" scripts_load
  check "an open task takes its answer" answer g-1
  check "and goes on to its end" soon is g-1 TaskCompleted
  echo "== the update"
  check "the update goes through" willow-server --yes update
  check "the service answers" soon answers
  check "with a third program" not grep -q "$(at current)" <<<"$changed $version"
  check "with its own Erlang" own_erlang willow
  check "all is there" all_kept
  add_tasks e-2
  systemctl restart willow
  check "a check builds a project in Erlang" soon built e-2
  check "back" willow-server --yes back
  check "all is there" all_kept
  check "an open task takes its answer" answer g-2
  check "and goes on to its end" soon is g-2 TaskCompleted
}

moved_last() {
  # What the check made itself, and `state` has seen as something of the server.
  gpasswd -d ann willow >/dev/null
  userdel -r ann 2>/dev/null
  last_part
}

# --- The end ---

last_part() {
  check "remote off" willow-server remote off
  rm /usr/local/bin/tailscale
  echo "== uninstall"
  local packages
  packages=$(sort -u /var/lib/willow-server/packages)
  : >/tmp/said
  hold_packages &
  sleep 1
  check "uninstall" willow-server --yes uninstall
  cp /tmp/said /tmp/uninstalled # as the next check writes to it
  check "it waited for another program that changed packages" grep "Another program is changing packages: python3" /tmp/uninstalled
  check "no user, program or directory is left" not sh -c \
    'id willow || id willow-build || pgrep -f ^/opt/willow/ || ls -d /opt/willow /etc/willow /srv/willow /var/lib/willow-server'
  check "nor one with the older names" not sh -c 'id factory || id factory-build || ls -d /opt/factory /etc/factory /srv/factory /var/lib/factory-server'
  check "no command is left" not sh -c 'ls /usr/local/bin /usr/local/sbin | grep "factory\|willow"'
  check "no unit and no rule either" not sh -c 'systemctl list-unit-files | grep "factory\|willow" | grep -v factory-reset || nft list ruleset | grep "factory\|willow"'
  check "its packages are gone" not grep -qxFf <(echo "$packages") <(dpkg-query -W -f='${binary:Package}\n')
  check "all else is as before" diff <(grep -v MainPID /root/state.before) <(state | grep -v MainPID)
  check "a backup is left" sh -c 'ls /var/backups/willow/*.tar.gz'
  check "the neighbour still answers" curl -fsS http://127.0.0.1:8630/
}

second() {
  echo "== after a reboot"
  check "the service is there by itself" soon answers
  check "the neighbour too, and is out of reach" not reach 127.0.0.1:8630
  check "the open task still waits" is g-4 GateOpened
  check "it takes the answer" answer g-4
  check "and goes on to its end" soon is g-4 TaskCompleted
  check "the timers are set" [ "$(systemctl is-active willow-nightly.timer willow-watch.timer | sort -u)" = active ]
}

case "${1:-}" in
  '') outside first reboot second pages browser last ;;
  later) outside later moved_last ;;
  moved) outside moved reboot moved_2 reboot moved_3 moved_last ;;
  inside)
    case "$2" in first | second | pages | later | moved | moved_2 | moved_3 | moved_last) "$2" ;; last) last_part ;; esac
    exit $wrong
    ;;
  *) sed -n '5,18s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac
