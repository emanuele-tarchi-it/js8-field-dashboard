# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Server web minimo: serve la pagina e lo stato. Accetta solo letture (GET/HEAD)."""

import ipaddress
import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

log = logging.getLogger(__name__)
WEB = Path(__file__).resolve().parent / "web"
PAGINE = {"/": ("index.html", "text/html"), "/stile.css": ("stile.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


def crea_server(config, stato, sistema):
    reti = [ipaddress.ip_network(r) for r in config["reti_consentite"]]

    class Gestore(BaseHTTPRequestHandler):
        server_version, sys_version = "stazione", ""
        timeout = 10

        def do_GET(self):
            if not any(ipaddress.ip_address(self.client_address[0]) in r for r in reti):
                self.send_error(403)
                return
            percorso = self.path.split("?", 1)[0]
            if percorso == "/api/stato":
                corpo, tipo = json.dumps(stato.istantanea(sistema.leggi())).encode(), "application/json"
            elif percorso in PAGINE:
                nome, tipo = PAGINE[percorso]
                corpo = (WEB / nome).read_bytes()
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", f"{tipo}; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src data:; frame-ancestors 'none'")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corpo)

        do_HEAD = do_GET

        def log_message(self, formato, *argomenti):
            log.debug(formato, *argomenti)  # una richiesta al secondo: mai nel log normale

    class Server(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request, client_address):
            log.debug("connessione interrotta da %s", client_address, exc_info=True)

    return Server((config["indirizzo"], config["porta"]), Gestore)
