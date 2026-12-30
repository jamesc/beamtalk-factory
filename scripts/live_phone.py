#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Runs a copy of the built project for scripts/check_phone_page.js, with messages to phones.

usage: scripts/live_phone.py <port> <remote port> <address> <port of the stand-in>

It sends every message to the stand-in on this machine, whatever the address of the phone. No setting
does that, so nobody can turn the messages of a real service: this changes the source of the copy.

Says `ready` once it answers. On stdin `break` makes the definition one that is refused, `mend` takes that back,
and any other line ends the service with `kill -9` and starts it again.
The end of stdin ends all and removes the copy.
"""

import base64
import os
import signal
import sys
import tempfile
import time
import urllib.request

import kill_rounds


def main():
    port, remote, address, push = sys.argv[1:5]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    base = os.path.realpath(tempfile.mkdtemp(prefix="factory-phone-"))
    service = kill_rounds.Service(base)
    path = service.copy + "/src/phone/phone_sender.bt"
    text = kill_rounds.read(path)
    field = "field: standIn :: Tuple(String, Integer) | Nil = "
    if text.count(field + "nil") != 1:
        sys.exit("phone_sender.bt has another field for the stand-in")
    kill_rounds.write(path, text.replace(field + "nil", f'{field}{{"127.0.0.1", {int(push)}}}'))
    # What waits two minutes in a real one waits three seconds here.
    for name, old, new in [("needs_you", "class settleMs -> Integer => 120000", "class settleMs -> Integer => 3000"),
                           ("phone_watch", "state: tickMs :: Integer = 20000", "state: tickMs :: Integer = 300")]:
        file = f"{service.copy}/src/phone/{name}.bt"
        text = kill_rounds.read(file)
        if text.count(old) != 1:
            sys.exit(f"{file} has not '{old}'")
        kill_rounds.write(file, text.replace(old, new))
    definition = base + "/tree/factory.yaml"
    good = kill_rounds.read(definition)
    service.env.update(FACTORY_DASHBOARD_PORT=port, FACTORY_REMOTE_PORT=remote, FACTORY_REMOTE_URL=address,
                       FACTORY_REMOTE_LOGINS="ann@example.com",
                       FACTORY_PHONE_KEY=base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("="))

    def start():
        pid = service.start()
        for _ in range(600):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/phone", timeout=5).read()
                print("ready", flush=True)
                return pid
            except OSError:
                time.sleep(0.1)
        sys.exit("the dashboard does not answer:\n" + kill_rounds.read(base + "/out"))

    try:
        pid = start()
        for line in sys.stdin:
            if line.strip() in ("break", "mend"):
                kill_rounds.write(definition, good + ("unknown: 1\n" if line.strip() == "break" else ""))
                continue
            service.kill(pid)
            pid = start()
        # What a phone gets must not stand in a log.
        secrets = [service.env["FACTORY_PHONE_KEY"], "googleapis.com/fcm", "vapid t="]
        for folder, _, names in os.walk(base):
            for name in names:
                if name.endswith((".log", "out")) and any(s in open(f"{folder}/{name}", errors="replace").read() for s in secrets):
                    sys.exit(f"{folder}/{name} has the key or an address")
        print("clean", flush=True)
    finally:
        service.remove()


if __name__ == "__main__":
    main()
