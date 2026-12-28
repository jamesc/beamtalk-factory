#!/bin/sh
# Starts the page and waits until it answers.
cd "$(dirname "$0")/.."
nohup beamtalk run Napkin main: > "${LOG:-/tmp/napkin.log}" 2>&1 &
for i in $(seq 100); do curl -s -o /dev/null http://127.0.0.1:4173/ && exit 0; sleep 0.2; done; exit 1
