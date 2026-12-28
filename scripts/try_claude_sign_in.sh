#!/usr/bin/env bash
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Tries Claude Code's sign-in as agents in containers are to have it, without a factory: one short
# question in a container that has a placeholder, and nono beside it, which adds the token.
#
#   bash scripts/try_claude_sign_in.sh tools
#
# `tools` is the name that the image got from `factory image build`. It asks for the token without
# showing it. The token is only in this process and, until nono has read it, in a file in memory.
# At the end nothing is left but the network `factory-outside`, which the factory uses too.
#
# The containers are started as `NonoLine` and `ContainerPrograms` do it. For a trial without the
# internet, FACTORY_TRY_NONO names another image of nono and FACTORY_TRY_UPSTREAM an address and
# port through which nono goes out.
set -euo pipefail
umask 077

worker=localhost/factory-${1:?which image, such as tools}:latest
nono=${FACTORY_TRY_NONO:-localhost/factory-nono:latest}
upstream=${FACTORY_TRY_UPSTREAM:-}
host=api.anthropic.com
name=factory-try-$$

die() {
    echo "$*" >&2
    exit 1
}

[ "$(id -u)" != 0 ] || die "run this as the user of the service, not as root"
for image in "$worker" "$nono"; do
    podman image exists "$image" || die "there is no image $image; make it with 'factory image build'"
done
memory=${XDG_RUNTIME_DIR:-/dev/shm}
[ "$(stat -f -c %T "$memory")" = tmpfs ] || memory=/dev/shm
[ "$(stat -f -c %T "$memory")" = tmpfs ] || die "there is no directory in memory for the token"
folder=$(mktemp -d "$memory/$name.XXXXXX")

clean() {
    trap - EXIT
    rm -rf "${folder:?}"
    podman rm --force --time=0 --ignore "$name" "$name-rules" "$name-nono" >/dev/null 2>&1 || true
    podman network rm --force "$name" >/dev/null 2>&1 || true
}
trap clean EXIT
trap 'exit 130' INT TERM HUP

IFS= read -rsp "The token of 'claude setup-token' (it isn't shown): " token
echo
token=${token//[[:space:]]/}
[ -n "$token" ] || die "no token was entered"

mkdir "$folder/keys" "$folder/out"
printf %s "$token" >"$folder/keys/TOKEN"
rules='[{"method":"GET","path":"/**"},{"method":"HEAD","path":"/**"},{"method":"POST","path":"/**"}]'
way=
[ -z "$upstream" ] || way=", \"upstream_proxy\": \"$upstream\""
cat >"$folder/profile.json" <<PROFILE
{"extends": "default", "meta": {"name": "factory"}, "network": {
  "allow_domain": [{"domain": "$host", "endpoints": $rules}],
  "custom_credentials": {"TOKEN": {"upstream": "https://$host", "credential_key": "file:///factory/keys/TOKEN",
    "env_var": "TOKEN", "inject_header": "Authorization", "credential_format": "Bearer {}", "endpoint_rules": $rules}},
  "credentials": ["TOKEN"]$way
}}
PROFILE

common=(--init --pull=never --http-proxy=false --env-host=false --cap-drop=all
    --security-opt=no-new-privileges --read-only --read-only-tmpfs=false --entrypoint= --timeout=300)
as_user=('--userns=keep-id:uid=1000,gid=1000' --user=1000:1000)

echo "Starting nono ..."
podman network create --ignore --opt=isolate=true factory-outside >/dev/null
podman network create --internal --disable-dns "$name" >/dev/null
podman create --name="$name-nono" "${common[@]}" "${as_user[@]}" --network=factory-outside \
    --tmpfs=/tmp:rw,nosuid,nodev,noexec,mode=1777,size=67108864 \
    --sysctl=net.ipv4.conf.all.route_localnet=1 \
    --env=HOME=/tmp --env=NO_COLOR=1 --env=NONO_NO_UPDATE_CHECK=1 --log-driver=k8s-file \
    --volume="$folder/profile.json:/factory/profile.json:ro" --volume="$folder/keys:/factory/keys:ro" \
    --volume="$folder/out:/factory/out:rw" "$nono" \
    nono proxy -v --listen=127.0.0.1 --no-auth --port=8080 --profile=/factory/profile.json \
    --connection-info=/factory/out/info >/dev/null
podman network connect "$name" "$name-nono"
podman start "$name-nono" >/dev/null

read -r inside gateway < <(podman inspect --type=container --format \
    "{{(index .NetworkSettings.Networks \"$name\").IPAddress}} {{(index .NetworkSettings.Networks \"factory-outside\").Gateway}}" \
    "$name-nono") || true
[ -n "${gateway:-}" ] || die "nono has no network: $(podman logs --tail=3 "$name-nono" 2>&1)"
client=${inside%.*}.$((${inside##*.} + 1))
cat >"$folder/rules" <<RULES
table inet factory {
chain bring { type nat hook prerouting priority -100; policy accept;
ip saddr $client ip daddr $inside fib daddr . iif type local tcp dport 8080 dnat ip to 127.0.0.1:8080
}
chain in { type filter hook input priority 0; policy drop;
iif lo accept
ct state established,related accept
ct status dnat ip saddr $client ip daddr 127.0.0.1 tcp dport 8080 accept
}
chain out { type filter hook output priority 0; policy drop;
oif lo accept
ct state established,related accept
ip daddr $gateway udp dport 53 accept
ip daddr $gateway tcp dport 53 accept
${upstream:+ip daddr ${upstream%:*} tcp dport ${upstream##*:} accept}
ip daddr { 0.0.0.0/8, 10.0.0.0/8, 100.64.0.0/10, 127.0.0.0/8, 169.254.0.0/16, 172.16.0.0/12, 192.0.0.0/24, 192.0.2.0/24, 192.168.0.0/16, 198.18.0.0/15, 198.51.100.0/24, 203.0.113.0/24, 224.0.0.0/3 } drop
ip6 daddr != 2000::/3 drop
tcp dport 443 accept
}
}
RULES
podman run --rm --name="$name-rules" "${common[@]}" --network="container:$name-nono" --user=0:0 \
    --cap-add=NET_ADMIN --log-driver=none --volume="$folder/rules:/factory/rules:ro" "$nono" \
    nft --file /factory/rules

for _ in $(seq 200); do
    grep -q 'END CERTIFICATE' "$folder/out/info" 2>/dev/null && break
    sleep 0.1
done
rm -rf "${folder:?}/keys"
grep -q 'END CERTIFICATE' "$folder/out/info" 2>/dev/null ||
    die "nono doesn't listen: $(podman logs --tail=3 "$name-nono" 2>&1)"
sed -nE 's/.*"ca_pem": *"([^"]*)".*/\1/p' "$folder/out/info" | sed 's/\\n/\n/g' >"$folder/ca.pem"

echo "Asking Claude one question. A token that is refused can take a minute ..."
said=$(podman run --rm --name="$name" "${common[@]}" "${as_user[@]}" --log-driver=none \
    --network="$name:ip=$client" --add-host="nono:$inside" --dns=127.0.0.1 \
    --tmpfs=/tmp:rw,nosuid,nodev,mode=1777 --workdir=/tmp --env=HOME=/tmp \
    --volume="$folder/ca.pem:/run/factory-ca.pem:ro" --env=NODE_EXTRA_CA_CERTS=/run/factory-ca.pem \
    --env=SSL_CERT_FILE=/run/factory-ca.pem --env=HTTPS_PROXY=http://nono:8080 \
    --env=CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 \
    --env=CLAUDE_CODE_OAUTH_TOKEN=factory-placeholder "$worker" \
    timeout 120 claude -p 'Answer with the one word: works' </dev/null 2>&1) && code=0 || code=$?
log=$(podman logs "$name-nono" 2>&1)

echo "Claude Code said: ${said//"$token"/<the token>}"
other=$(sed -nE 's/.* proxy request denied .*host=([A-Za-z0-9.:_-]+).*/\1/p' <<<"$log" | sort -u | tr '\n' ' ')
[ -z "$other" ] || echo "nono refused these hosts: $other"
case $said$log in
    *"$token"*) die "The token is in what Claude Code or nono printed. That must not be: please report it, without the token." ;;
esac
[ "$code" = 0 ] || die "It did not work (exit code $code)."
echo "It works: the token reached Claude through nono, and the container only had a placeholder."
