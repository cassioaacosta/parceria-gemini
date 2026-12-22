"""API local de mentira (127.0.0.1) para provar o harness sem gastar uso: devolve ao Claude Code um roteiro fixo de turnos.

Cada turno é uma lista de blocos: "texto" ou (ferramenta, entrada). O turno é escolhido pelo número de respostas já dadas.
"""
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Simulador:
    def __init__(self, roteiro):
        self.roteiro, self.pedidos = roteiro, []
        sim = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _fim(self, cod, corpo, tipo="application/json"):
                self.send_response(cod)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def do_GET(self):
                self._fim(404, b"{}")

            def do_POST(self):
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if not self.path.startswith("/v1/messages") or "count_tokens" in self.path:
                    return self._fim(404, b"{}")
                sim.pedidos.append(d)
                n = sum(m.get("role") == "assistant" for m in d.get("messages", []))
                blocos = sim.roteiro[n] if d.get("tools") and n < len(sim.roteiro) else ["ok"]
                self._fim(200, sim.sse(d.get("model", "x"), n, blocos), "text/event-stream")

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.handle_error = lambda *a: None  # o cliente fecha conexões à vontade
        self.url = f"http://127.0.0.1:{self.srv.server_port}"

    @staticmethod
    def sse(modelo, n, blocos):
        ev = [("message_start", {"message": {"id": f"msg_{n}", "type": "message", "role": "assistant", "model": modelo, "content": [],
                                             "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}})]
        for i, b in enumerate(blocos):
            if isinstance(b, str):
                ev += [("content_block_start", {"index": i, "content_block": {"type": "text", "text": ""}}),
                       ("content_block_delta", {"index": i, "delta": {"type": "text_delta", "text": b}})]
            else:
                ev += [("content_block_start", {"index": i, "content_block": {"type": "tool_use", "id": f"toolu_{n}_{i}", "name": b[0], "input": {}}}),
                       ("content_block_delta", {"index": i, "delta": {"type": "input_json_delta", "partial_json": json.dumps(b[1])}})]
            ev.append(("content_block_stop", {"index": i}))
        usa = any(not isinstance(b, str) for b in blocos)
        ev += [("message_delta", {"delta": {"stop_reason": "tool_use" if usa else "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 5}}),
               ("message_stop", {})]
        return "".join(f"event: {t}\ndata: {json.dumps({'type': t, **c})}\n\n" for t, c in ev).encode()

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()
