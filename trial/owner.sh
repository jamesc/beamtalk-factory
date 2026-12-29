#!/bin/bash
# The way of docs/server.md, by a user who may use sudo. Goes on after a failure and says so.
set -u
REF=$1; T=$(cd "$(dirname "$0")" && pwd); cd /; bad=0
export SYSTEMD_PAGER=cat PAGER=cat
ok() { local w=$1; shift; if "$@" >/tmp/said 2>&1; then echo "OK    $w"; else echo "WRONG $w"; tail -8 /tmp/said; bad=1; fi; }
part() { printf '\n######## %s   (%s)\n' "$1" "$(date +%T)"; }
tty() { python3 $T/terminal.py "$@"; }
F="sudo factory-server"
others() { sudo docker inspect -f '{{.State.StartedAt}} {{.State.Pid}} {{.RestartCount}}' web; sudo iptables-save | grep -v '^#' | sed 's/\[.*//'; systemctl show -p MainPID,ActiveEnterTimestamp docker containerd ssh; }
pk() { dpkg-query -W -f='${binary:Package} ${Version}\n' | sort; }
part machine; . /etc/os-release; echo "$PRETTY_NAME"; uname -r; sudo --version | head -1; ls --version | head -1; systemctl --version | head -1; nft --version; openssl version; python3 --version; ldd --version | head -1; free -g; df -h /; virt=$(systemd-detect-virt); echo "$virt"
docker version --format '{{.Server.Version}}' 2>/dev/null || curl -fsSL https://get.docker.com | sudo sh >/tmp/docker.log 2>&1 || tail /tmp/docker.log
sudo docker run -d --restart unless-stopped --name web -p 7070:80 nginx:alpine; sleep 4; ok "web answers" curl -fsS http://127.0.0.1:7070/
others >/tmp/others.before; pk >/tmp/pk.before
part "clone and look"
sudo apt-get update -q >/dev/null; sudo apt-get install -y -q git >/dev/null
sudo git clone -q -b "$REF" https://github.com/jamesc/beamtalk-willow.git /root/beamtalk-willow
S=/root/beamtalk-willow/server/factory-server
tty 100 "sudo $S look" 'y/N\]' y; echo "status $?"
sudo mkdir -p /etc/factory; printf 'DISK_GB=60\nMEMORY_GB=9\nFACTORY_REF=%s\n' "$REF" | sudo tee /etc/factory/server.conf
part setup
tty 1500 "sudo $S setup" 'y/N\]' y; s=$?; echo "status $s"
[ $s = 0 ] || { echo "WRONG setup"; bad=1; sudo journalctl -u 'factory*' --no-pager -o cat | tail -40; }
part keys
tty 60 "$F keys" 'GH_TOKEN[^:]*: ' ghp_madeup0000000000000000000000000000 'LINEAR_API_KEY[^:]*: ' lin_api_madeup1 'LINEAR_WRITE_KEY[^:]*: ' lin_api_madeup2 'CLAUDE_CODE_OAUTH_TOKEN[^:]*: ' sk-ant-oat01-madeup; echo "status $?"
ok "four keys are there" test "$(sudo grep -c madeup /etc/factory/keys.env)" = 4
ok "restart" sudo systemctl restart factory
part check
tty 120 "$F check"; echo "status $?"
part "a second setup"
tty 300 "sudo $S setup" 'y/N\]' y | tail -8
part "stays up"; sleep 100
ok "it runs, and never restarted" sh -c '[ "$(systemctl show -p NRestarts --value factory)" = 0 ] && systemctl is-active factory'
ok "the dashboard answers" sh -c 'curl -fsS http://127.0.0.1:$(sed -n s/^FACTORY_DASHBOARD_PORT=//p /etc/factory/factory.env)/api/service'
ok "the timers' runs are fine" sh -c 'systemctl start factory-watch 2>/dev/null || sudo systemctl start factory-watch; ! systemctl is-failed factory-watch'
ok "willow status" willow status; cat /tmp/said
echo "-- journal"; sudo journalctl -u 'factory*' -p warning --no-pager -o cat | tail -15; sudo journalctl -k --no-pager | grep -i 'apparmor.*DENIED' | tail -5
echo "-- agents"; for a in 127.0.0.1:7070 172.17.0.1:7070; do $F run curl -sS -m 5 -o /dev/null http://$a/ && { echo "WRONG an agent reaches $a"; bad=1; }; done
ok "an agent reaches the internet" $F run curl -sS -m 20 -o /dev/null https://github.com
ok "erlang, node, rust, claude" $F run sh -c 'cd /tmp && erl -noshell -eval "crypto:start(), halt()." && node -e 0 && cargo --version && claude --version && just --version'
if id bob >/dev/null 2>&1; then
  part "a user whose sudo asks for a password"
  tty 60 "sudo -iu bob willow status" 'assword[^:]*: ?$' madeup-password; echo "status $?"
fi
part "remote without Tailscale"
tty 150 "$F remote" 'y/N\]' y 'https://login.tailscale.com/\S+\s' '^C'; echo "status $?"
tty 60 "$F remote" 'y/N\]' y; echo "status $?, 1 is right"
ok "the service still runs" systemctl is-active factory
part "try-sign-in"
image=jamesc/beamtalk-dev
token=$(curl -fsS "https://ghcr.io/token?scope=repository:$image:pull" | jq -r .token)
digest=$(curl -fsSI -H "Authorization: Bearer $token" -H "Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.v2+json" "https://ghcr.io/v2/$image/manifests/latest" | tr -d '\r' | awk 'tolower($1) == "docker-content-digest:" { print $2 }')
echo "$digest"
tty 900 "$F try-sign-in ghcr.io/$image@$digest" 'y/N\]' y "isn't shown\): " sk-ant-oat01-madeup-token | tee /tmp/try.log | tail -60
ok "401 from Claude" grep -q 401 /tmp/try.log
dpkg-query -W podman uidmap catatonit crun netavark passt
others | diff /tmp/others.before - && echo "OK    docker is untouched" || { echo "LOOK  a difference in what docker has"; }
part uninstall
tty 300 "$F uninstall" 'y/N\]' y | tail -40; echo "status $?"
ok "nothing is left" sh -c '! id factory && ! id factory-build && ! ls -d /opt/factory /etc/factory /srv/factory /var/lib/factory-server /usr/local/bin/willow /usr/local/bin/factory /usr/local/sbin/factory-server && ! systemctl list-unit-files | grep factory | grep -v factory-reset && ! sudo nft list ruleset | grep factory && ! sudo losetup -a | grep factory'
others | diff /tmp/others.before - && echo "OK    docker is untouched" || { echo "WRONG something of docker changed"; bad=1; }
ok "web answers" curl -fsS http://127.0.0.1:7070/
echo "-- packages that differ"; pk | diff /tmp/pk.before -
systemctl --failed --no-pager; ls -l /var/backups/factory
echo "RESULT $bad"; exit $bad
