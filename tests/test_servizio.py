# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Server web, letture di sistema, configurazione, simulatore, garanzia di sola lettura."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from stazione import config, simulatore
from stazione.fonti import crea_fonti
from stazione.server import crea_server
from stazione.sistema import Sistema

from .aiuti import Banco
from .test_js8call import porta_libera

RADICE = Path(__file__).resolve().parent.parent


class SistemaFinto:
    def leggi(self):
        return {"qdx": "ASSENTE", "ethernet": "COLLEGATA", "ntp": "SINCRONIZZATA"}


class Web(unittest.TestCase):
    def avvia(self, **web):
        self.banco = Banco(web={"indirizzo": "127.0.0.1", "porta": 0, **web})
        server = crea_server({**self.banco.config["web"], "porta": 0}, self.banco.stato, SistemaFinto())
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_pagine_e_stato(self):
        base = self.avvia()
        for percorso in ("/", "/stile.css", "/app.js"):
            self.assertEqual(urllib.request.urlopen(base + percorso).status, 200)
        d = json.load(urllib.request.urlopen(base + "/api/stato"))
        self.assertEqual((d["nominativo"], d["stato"]["codice"]), ("N0CALL", "IN ATTESA"))

    def test_nessun_dato_locale_esposto(self):
        testo = urllib.request.urlopen(self.avvia() + "/api/stato").read().decode()
        self.assertNotIn("ESEMPIO", testo)
        self.assertNotIn("antenna", testo)

    def codice(self, richiesta):
        try:
            return urllib.request.urlopen(richiesta).status
        except urllib.error.HTTPError as e:
            e.close()
            return e.code

    def test_solo_lettura_e_niente_file_arbitrari(self):
        base = self.avvia()
        for metodo in ("POST", "PUT", "DELETE", "PATCH"):
            self.assertEqual(self.codice(urllib.request.Request(base + "/api/stato", b"{}", method=metodo)), 501)
        for percorso in ("/../config.py", "/%2e%2e/config.py", "/config.example.toml", "/api/tx"):
            self.assertEqual(self.codice(base + percorso), 404)

    def test_reti_non_consentite_rifiutate(self):
        self.assertEqual(self.codice(self.avvia(reti_consentite=["192.168.0.0/16"]) + "/api/stato"), 403)


class LettureDiSistema(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.radice = Path(temporanea.name)
        self.mono = 0
        self.s = Sistema({"interfaccia_ethernet": "eth0", "nome_usb_qdx": "QDX"}, self.radice, lambda: self.mono)

    def scrivi(self, percorso, testo):
        p = self.radice / percorso
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(testo)

    def test_qdx(self):
        self.assertEqual(self.s.qdx(), "SCONOSCIUTO")
        self.scrivi("sys/bus/usb/devices/1-1/product", "Tastiera\n")
        self.assertEqual(self.s.qdx(), "ASSENTE")
        self.scrivi("sys/bus/usb/devices/1-2/product", "QDX Transceiver\n")
        self.assertEqual(self.s.qdx(), "COLLEGATO")

    def test_ethernet(self):
        self.assertEqual(self.s.ethernet(), "SCONOSCIUTO")
        (self.radice / "sys/class/net").mkdir(parents=True)
        self.assertEqual(self.s.ethernet(), "ASSENTE")
        self.scrivi("sys/class/net/eth0/carrier", "0\n")
        self.assertEqual(self.s.ethernet(), "SCOLLEGATA")
        self.scrivi("sys/class/net/eth0/carrier", "1\n")
        self.assertEqual(self.s.ethernet(), "COLLEGATA")

    @unittest.skipUnless(shutil.which("timedatectl"), "timedatectl assente")
    def test_ntp_concorda_con_timedatectl(self):
        e = subprocess.run(["timedatectl", "show", "--property=NTPSynchronized", "--value"],
                           capture_output=True, text=True)
        if e.returncode:
            self.skipTest("timedatectl non utilizzabile qui")
        self.assertEqual(self.s.ntp(), {"yes": "SINCRONIZZATA", "no": "NON SINCRONIZZATA"}[e.stdout.strip()])

    def test_processo_js8call(self):
        self.s.aggiorna()
        self.assertIsNone(self.s.leggi()["programma_aperto_da_s"])
        self.scrivi("proc/42/comm", "js8call\n")
        self.s.aggiorna()
        self.mono = 60
        self.s.aggiorna()
        self.assertEqual(self.s.leggi()["programma_aperto_da_s"], 60)


class Configurazione(unittest.TestCase):
    def carica(self, testo):
        with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as f:
            f.write(testo)
        self.addCleanup(os.unlink, f.name)
        return config.carica(f.name)

    def test_file_locale_parziale(self):
        c = self.carica('[js8call]\nporta = 2300\n')
        self.assertEqual((c["js8call"]["porta"], c["web"]["porta"]), (2300, 8080))

    def test_errori_chiari(self):
        for testo in ('[js8call]\nporta = "x"', "[web]\nporta = 0", "[pippo]\na = 1", "[web]\npippo = 1",
                      '[web]\nreti_consentite = ["casa"]', "[web", '[sistema]\ninterfaccia_ethernet = "../x"'):
            with self.assertRaises(config.ErroreConfigurazione, msg=testo):
                self.carica(testo)


class SimulatoreVersoDashboard(unittest.TestCase):
    """Percorso completo: simulatore -> UDP -> interpretazione -> stato."""

    def test_scenario_chiuso(self):
        porta = porta_libera()
        b = Banco(js8call={"porta": porta})
        fonte, = crea_fonti(b.config, b.stato)
        fonte.start()
        self.addCleanup(fonte.join, 3)
        self.addCleanup(fonte.ferma)
        self.assertTrue(fonte.pronta.wait(3))
        simulatore.esegui("chiuso", "N0CALL", porta)
        for _ in range(50):
            v = b.vedi()
            if v["stato"]["motivo"] == "JS8Call chiuso":
                break
            time.sleep(0.05)
        self.assertEqual(v["stato"]["motivo"], "JS8Call chiuso")
        self.assertEqual(v["dati"]["origine"], "SIMULATO")
        self.assertEqual([a["categoria"] for a in v["ascolti"]],
                         ["HEARTBEAT", "DIRETTO", "GENERALE", "DIRETTO", "GENERALE"])
        self.assertTrue(all(a["storico"] for a in v["ascolti"]))


class SolaLettura(unittest.TestCase):
    """La dashboard non contiene codice capace di trasmettere, comandare o aprire la seriale."""

    def test_sorgenti(self):
        vietati = re.compile(r"sendto|\.send\(|sendall|\.connect\(|/dev/|import serial|TX\.SEND|SET_FREQ|"
                             r"RIG\.SET|MODE\.SET")
        for f in (RADICE / "stazione").rglob("*.py"):
            if f.name == "simulatore.py":
                continue  # parla solo con la dashboard, su 127.0.0.1
            self.assertIsNone(vietati.search(f.read_text()), f.name)

    def test_pagina_senza_comandi(self):
        for f in (RADICE / "stazione" / "web").iterdir():
            self.assertIsNone(re.search(r"<button|<a |<form|<input|onclick|\"click\"|innerHTML|POST", f.read_text()), f.name)


class NessunDatoPersonale(unittest.TestCase):
    def test_configurazione_di_esempio_generica(self):
        c = config.carica(config.ESEMPIO)["stazione"]
        self.assertEqual(c["nominativo"], "N0CALL")
        self.assertTrue(c["locatore"].startswith("ESEMPIO") and c["antenna"].startswith("ESEMPIO"))
