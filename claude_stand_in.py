# A stand-in for api.anthropic.com behind a CONNECT proxy: takes one token, answers "works".
import http.server, json, os, socket, ssl, threading
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain("/stand-in/host.pem", "/stand-in/host.key")
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def out(self, code, kind, body):
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.do()
    def do_HEAD(self): self.do()
    def do_POST(self): self.do()
    def do(self):
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n)
        ok = self.headers.get("Authorization") == "Bearer made-up-token"
        print(self.command, self.path, "token" if ok else "OTHER", flush=True)
        if not ok: return self.out(401, "application/json", b'{"type":"error","error":{"type":"authentication_error","message":"bad token"}}')
        if "/v1/messages" not in self.path or "count_tokens" in self.path: return self.out(200, "application/json", b'{"input_tokens":1}')
        q = json.loads(body); u = {"input_tokens": 1, "output_tokens": 1}
        m = {"id": "msg_1", "type": "message", "role": "assistant", "model": q.get("model"), "content": [], "stop_reason": None, "stop_sequence": None, "usage": u}
        if not q.get("stream"):
            m.update(content=[{"type": "text", "text": "works"}], stop_reason="end_turn"); return self.out(200, "application/json", json.dumps(m).encode())
        ev = [("message_start", {"message": m}), ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
              ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": "works"}}), ("content_block_stop", {"index": 0}),
              ("message_delta", {"delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 1}}), ("message_stop", {})]
        self.out(200, "text/event-stream", "".join(f"event: {k}\ndata: {json.dumps({'type': k, **v})}\n\n" for k, v in ev).encode())
def one(c):
    try:
        got = b""
        while b"\r\n\r\n" not in got: got += c.recv(65536)
        print(got.split(b"\r\n")[0].decode(), flush=True)
        c.sendall(b"HTTP/1.1 200 ok\r\n\r\n")
        H(tls.wrap_socket(c, server_side=True), ("x", 0), None)
    except Exception as e: print("problem", repr(e), flush=True)
s = socket.create_server(("0.0.0.0", 9100)); print("ready", flush=True)
while True: threading.Thread(target=one, args=(s.accept()[0],), daemon=True).start()
