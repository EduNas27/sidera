#!/usr/bin/env python3
"""Só para as máquinas de teste: entrega os roteiros e guarda as respostas em saida/respostas. Escuta só neste PC (a máquina virtual chega por 10.0.2.2)."""
import http.server, os, pathlib, re
aqui = pathlib.Path(__file__).resolve().parent
resp = aqui.parent / "saida/respostas"; resp.mkdir(parents=True, exist_ok=True)


class S(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a): super().__init__(*a, directory=str(aqui))

    def do_POST(self):
        nome = re.sub(r"[^\w.-]", "_", os.path.basename(self.path))
        (resp / nome).write_bytes(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200); self.end_headers()

    def log_message(self, *a): pass


http.server.ThreadingHTTPServer(("127.0.0.1", 8045), S).serve_forever()
