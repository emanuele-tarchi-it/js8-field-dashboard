# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Avvio: python3 -m stazione [--config FILE] [--demo [--scenario NOME]]"""

import argparse
import logging
import signal
import sys
import threading

from . import __version__, config as configurazione, simulatore
from .fonti import crea_fonti
from .server import crea_server
from .sistema import Sistema
from .stato import Stato


def main():
    p = argparse.ArgumentParser(prog="stazione", description="Dashboard in sola lettura della stazione")
    p.add_argument("--config", help="file di configurazione locale")
    p.add_argument("--demo", action="store_true", help="avvia anche il simulatore (dati finti)")
    p.add_argument("--scenario", choices=simulatore.SCENARI, default="ciclo", help="con --demo: cosa simulare")
    p.add_argument("--versione", action="version", version=__version__)
    opzioni = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    try:
        config = configurazione.carica(opzioni.config)
    except configurazione.ErroreConfigurazione as e:
        sys.exit(f"Configurazione non valida: {e}")

    if opzioni.demo:
        config["simulazione"]["accetta"] = True  # richiesta esplicita, solo per questa esecuzione
    stato, sistema = Stato(config), Sistema(config["sistema"])
    sistema.start()
    for fonte in crea_fonti(config, stato):
        fonte.start()
    try:
        server = crea_server(config["web"], stato, sistema)
    except OSError as e:
        sys.exit(f"Porta web {config['web']['porta']} non disponibile: {e}")
    if opzioni.demo:
        threading.Thread(target=simulatore.esegui, daemon=True, kwargs={
            "scenario": opzioni.scenario, "nominativo": config["stazione"]["nominativo"],
            "porta": config["js8call"]["porta"]}).start()

    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown).start())
    logging.info("dashboard %s su http://localhost:%d", __version__, config["web"]["porta"])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
