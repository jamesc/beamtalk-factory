#!/bin/bash
# A setup that the older script stopped at docker-socket-proxy goes on, and no agent gets through.
set -u; REF=$1; T=$(cd "$(dirname "$0")" && pwd); cd /; bad=0
say() { printf '%s\n' "$*"; }; wrong() { say "WRONG $*"; bad=1; }
D=/root/beamtalk-willow; S=$D/server/factory-server
docker run -d --restart unless-stopped --name web -e DB_PASSWORD=topsecret -p 7070:80 nginx:alpine >/dev/null
proxy() { docker rm -f proxy >/dev/null 2>&1; docker run -d --restart unless-stopped --name proxy -e POST=0 -e CONTAINERS=1 -e SERVICES=1 -e TASKS=1 -e EVENTS=1 -e PING=1 -e VERSION=1 \
  -e AUTH=0 -e BUILD=0 -e COMMIT=0 -e CONFIGS=0 -e DISTRIBUTION=0 -e EXEC=0 -e IMAGES=0 -e INFO=0 -e NETWORKS=0 -e NODES=0 -e PLUGINS=0 -e SECRETS=0 -e SESSION=0 -e SWARM=0 -e SYSTEM=0 -e VOLUMES=0 \
  -v /var/run/docker.sock:/var/run/docker.sock:ro "$@" ghcr.io/tecnativa/docker-socket-proxy >/dev/null; sleep 4; }
id=$(docker inspect -f '{{.Id}}' web)
others() { docker inspect -f '{{.Name}} {{.State.StartedAt}} {{.State.Pid}}' web proxy; sudo iptables-save | grep -v '^#' | sed 's/\[.*//'; }
as() { local u=$1; shift; sudo runuser -u "$u" -- "$@"; }
reach() { # port, addresses: root gets it, the two users don't
  local port=$1 a u; shift
  for a in "$@"; do
    if curl -sg -m 4 "http://$a:$port/containers/$id/json" | grep -q topsecret; then say "      others get the password at $a:$port"; else say "      (nobody answers at $a:$port)"; fi
    for u in factory factory-build; do as $u curl -sg -m 4 "http://$a:$port/containers/$id/json" | grep -q . && wrong "$u reads $a:$port"; done
    sudo factory-server run curl -sg -m 4 "http://$a:$port/containers/$id/json" | grep -q . && wrong "an agent reads $a:$port"
  done; say "ok    asked at $*"; }
addresses() { echo 127.0.0.1 '[::1]' $(hostname -I | tr ' ' '\n' | sed 's/.*:.*/[&]/') $(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' proxy); }
proxy -p 127.0.0.1:2375:2375; others >/tmp/before
say "== the older script"
sudo git clone -q https://github.com/jamesc/beamtalk-willow.git $D; sudo git -C $D reset -q --hard 12cdfc4
sudo mkdir -p /etc/factory; printf 'DISK_GB=60\nMEMORY_GB=9\n' | sudo tee /etc/factory/server.conf
python3 $T/terminal.py 600 "sudo $S setup" 'y/N\]' y | tail -4; id factory; ls /opt/factory
say "== pull, and setup again"
sudo git -C $D pull -q origin "$REF"; echo "FACTORY_REF=$REF" | sudo tee -a /etc/factory/server.conf
python3 $T/terminal.py 1200 "sudo $S setup" 'y/N\]' y >/tmp/setup.log; s=$?; echo "status $s"; grep -n 'network \|==' /tmp/setup.log; tail -4 /tmp/setup.log; [ $s = 0 ] || { wrong setup; tail -40 /tmp/setup.log; }
sudo factory-server check | grep 'network\|service\|warning'
say "== who reaches it"; reach 2375 $(addresses)
sudo rm /run/factory-fence; time sudo factory-server prepare
say "== while the proxy restarts"
cat >/tmp/loop.sh <<'L'
end=$((SECONDS+25)); n=0; got=0; while [ $SECONDS -lt $end ]; do n=$((n+1)); curl -s -m 1 "http://127.0.0.1:2375/containers/$1/json" | grep -q topsecret && got=$((got+1)); done; echo "$(id -un): $n requests, $got answered"
L
chmod 755 /tmp/loop.sh; as factory bash /tmp/loop.sh "$id" >/tmp/l1 & bash /tmp/loop.sh "$id" >/tmp/l2 & sleep 3; docker restart proxy >/dev/null; sleep 6; docker restart proxy >/dev/null; wait; cat /tmp/l1 /tmp/l2
grep -q ' 0 answered' /tmp/l1 || wrong "answered during a restart"
others | diff <(grep -v /proxy /tmp/before) <(others | grep -v /proxy) && say "ok    docker's rules and web are as before"
say "== published for all, with another port inside, in a network of its own"
docker network create own >/dev/null; proxy --network own -p 2376:2375; reach 2376 $(addresses); reach 2375 $(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' proxy)
say "== with the host's network"; proxy --network host; reach 2375 $(addresses)
say "== Docker without docker-proxy"
[ -f /etc/docker/daemon.json ] || echo '{}' | sudo tee /etc/docker/daemon.json >/dev/null
jq '. + {"userland-proxy": false}' /etc/docker/daemon.json >/tmp/dj; sudo cp /tmp/dj /etc/docker/daemon.json; sudo systemctl restart docker; sleep 3
proxy -p 127.0.0.1:2375:2375 -p 2376:2375; reach 2375 $(addresses); reach 2376 $(addresses)
say "== a table without the rule"
sudo sed '/ct original proto-dst/d; s/@theirs counter reject/@theirs counter accept/; s/counter reject comment/counter accept comment/' $D/server/factory-server | sudo tee $D/server/factory-server-open >/dev/null; sudo chmod 755 $D/server/factory-server-open
sudo $D/server/factory-server-open prepare; [ $? = 1 ] && say "ok    refused" || wrong "an open port was taken for shut"
sudo rm /run/factory-fence; sudo factory-server prepare && say "ok    shut again"; sudo systemctl restart factory; systemctl is-active factory
sudo nft list table inet factory_server | grep counter
python3 $T/terminal.py 300 "sudo factory-server uninstall" 'y/N\]' y | tail -5
echo "RESULT $bad"; exit $bad
