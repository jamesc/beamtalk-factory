# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0

# Stands in for the internet in ContainerPodmanTest. It is a proxy, as nono can have one before it,
# and answers for every host itself, with the certificate in this directory. It prints what
# arrives, one line of JSON for each request. The answer to /repeat has that line too, and
# /to/<host>/<path> redirects there.
import json
import os
import socket
import ssl
import threading

here = os.path.dirname(os.path.abspath(__file__))
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain(f"{here}/host.pem", f"{here}/host.key")


def head(stream):
    got = b""
    while b"\r\n\r\n" not in got:
        more = stream.recv(65536)
        if not more:
            break
        got += more
    return got.partition(b"\r\n\r\n")[0].decode("latin1").split("\r\n")


def answer(plain):
    try:
        first, *headers = head(plain)
        verb, host = first.split()[:2]
        if verb != "CONNECT":
            print(json.dumps({"host": "unencrypted", "request": first, "headers": headers}), flush=True)
            return
        plain.sendall(b"HTTP/1.1 200 ok\r\n\r\n")
        if not host.endswith(":443"):
            if plain.recv(1, socket.MSG_PEEK) == b"\x16":
                print(json.dumps({"host": "unopened", "request": host, "headers": []}), flush=True)
                return
            first, *headers = head(plain)
            print(json.dumps({"host": "unencrypted", "request": first, "headers": headers}), flush=True)
            return
        with tls.wrap_socket(plain, server_side=True) as stream:
            first, *headers = head(stream)
            seen = json.dumps({"host": host, "request": first, "headers": headers})
            print(seen, flush=True)
            path = first.split()[1]
            code, more, body = "200 ok", "", "ok"
            if path.startswith("/to/"):
                code, more = "302 found", f"Location: https://{path[4:]}\r\n"
            elif path == "/repeat":
                body = seen
            text = f"HTTP/1.1 {code}\r\n{more}Content-Length: {len(body) + 1}\r\nConnection: close\r\n\r\n{body}\n"
            stream.sendall(text.encode())
    except (OSError, IndexError) as problem:
        print(json.dumps({"problem": repr(problem)}), flush=True)
    finally:
        plain.close()


with socket.create_server(("0.0.0.0", 9100)) as server:
    print("ready", flush=True)
    while True:
        threading.Thread(target=answer, args=(server.accept()[0],), daemon=True).start()
