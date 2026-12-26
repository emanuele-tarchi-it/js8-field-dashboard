# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Interpretazione dei messaggi JS8Call e ricezione UDP."""

import json
import socket
import unittest
from pathlib import Path

from stazione.eventi import Ascolto, Chiusura, Contatto, Frequenza, Ptt
from stazione.fonti.js8call import FonteJS8Call, interpreta

from .aiuti import js8

ESEMPI = Path(__file__).parent / "dati" / "js8call-2.2.0-esempi.jsonl"


def eventi(tipo, valore="", **params):
    return interpreta(js8(tipo, valore, **params)).eventi


class MessaggiDiEsempio(unittest.TestCase):
    """Stessi campi spediti da un JS8Call 2.2.0 vero; valori inventati."""

    def test_tutti_riconosciuti_e_reali(self):
        pacchetti = [interpreta(r) for r in ESEMPI.read_bytes().splitlines()]
        self.assertGreater(len(pacchetti), 5)
        self.assertTrue(all(p and not p.simulato and p.modo == "JS8" for p in pacchetti))
        self.assertEqual(pacchetti[0].eventi, (Contatto("2.2.1-devel"),))
        frequenze = [e.dial_hz for p in pacchetti for e in p.eventi if isinstance(e, Frequenza)]
        self.assertEqual(frequenze[0], 0)
        self.assertEqual(frequenze[-1], 14_078_000)


class Interpretazione(unittest.TestCase):
    def test_diretto_formato_2_2(self):
        a = eventi("RX.DIRECTED", "TST1A: N0CALL SNR -12 \u2662 ", FROM="TST1A", TO="N0CALL", CMD=" SNR",
                   GRID="", SNR=-8, OFFSET=1500, DIAL=7078000, UTC=1798300000000)[-1]
        self.assertEqual(a, Ascolto("messaggio", "TST1A", "N0CALL", "N0CALL SNR -12", False, None,
                                    -8, 1500, 1798300000000))

    def test_diretto_formato_3_0_senza_mittente_nel_testo(self):
        a = eventi("RX.DIRECTED", "N0CALL SNR -12 \u2662 ", FROM="TST1A", TO="N0CALL", CMD=" SNR")[-1]
        self.assertEqual((a.nominativo, a.testo), ("TST1A", "N0CALL SNR -12"))

    def test_heartbeat(self):
        a = eventi("RX.DIRECTED", "TST1A: @HB HEARTBEAT BB22", FROM="TST1A", TO="@HB",
                   CMD=" HEARTBEAT", GRID=" BB22")[-1]
        self.assertTrue(a.heartbeat)
        self.assertEqual(a.locatore, "BB22")

    def test_frammenti(self):
        a = eventi("RX.ACTIVITY", "TST1A: @HB HEARTBEAT BB22 ", SNR=-3)[-1]
        self.assertEqual((a.genere, a.nominativo, a.heartbeat, a.locatore), ("frammento", "TST1A", True, "BB22"))
        a = eventi("RX.ACTIVITY", "SEGUITO DEL TESTO \u2662 ")[-1]
        self.assertEqual((a.nominativo, a.testo), (None, "SEGUITO DEL TESTO"))
        self.assertFalse(any(isinstance(e, Ascolto) for e in eventi("RX.ACTIVITY", "  ")))

    def test_spot(self):
        a = eventi("RX.SPOT", CALL="TST1A", GRID=" BB22", SNR=-3, DIAL=7078000, OFFSET=900)[-1]
        self.assertEqual((a.genere, a.nominativo, a.locatore, a.snr), ("spot", "TST1A", "BB22", -3))

    def test_ptt_frequenza_chiusura(self):
        self.assertIn(Ptt(True), eventi("RIG.PTT", "on", PTT=True))
        self.assertIn(Ptt(False), eventi("RIG.PTT", "off", PTT=False))
        self.assertIn(Frequenza(7078000), eventi("RIG.FREQ", DIAL=7078000))
        self.assertEqual(eventi("CLOSE"), (Chiusura(),))

    def test_marcatura_simulato(self):
        self.assertTrue(interpreta(js8("PING", SIM=True)).simulato)
        self.assertFalse(interpreta(js8("PING")).simulato)

    def test_dati_non_validi_ignorati(self):
        for dati in (b"", b"ciao", b"\xff\xfe", b"[]", b"3", b'{"type":5}', b"[" * 50000):
            self.assertIsNone(interpreta(dati), dati[:20])

    def test_campi_assenti_o_sbagliati_non_fanno_cadere(self):
        for tipo in ("RX.DIRECTED", "RX.ACTIVITY", "RX.SPOT", "RIG.PTT", "RIG.FREQ", "PING", "ALTRO"):
            for params in (None, [], {}, {"SNR": "x", "UTC": None, "DIAL": {}, "GRID": 7, "CALL": [],
                                          "FROM": 1, "PTT": "on", "OFFSET": 1e400}):
                corpo = {"type": tipo, "value": None, "params": params}
                self.assertIsNotNone(interpreta(json.dumps(corpo).encode()))

    def test_locatore_inventato_scartato_e_testo_ripulito(self):
        a = eventi("RX.DIRECTED", "TST1A: X\x00\x1b[31m\nY " + "Z" * 900, FROM="TST1A", TO="X", GRID="ZZ99")[-1]
        self.assertIsNone(a.locatore)
        self.assertTrue(a.testo.isprintable())
        self.assertLessEqual(len(a.testo), 300)


class Raccoglitore:
    def __init__(self):
        self.pacchetti, self.errori = [], []

    def ricevi(self, p):
        self.pacchetti.append(p)

    def errore_fonte(self, e):
        self.errori.append(e)


def porta_libera():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Ricezione(unittest.TestCase):
    def test_riceve_e_non_risponde_mai(self):
        porta, raccolta = porta_libera(), Raccoglitore()
        fonte = FonteJS8Call({"indirizzo": "127.0.0.1", "porta": porta}, raccolta)
        fonte.start()
        self.addCleanup(fonte.join, 3)
        self.addCleanup(fonte.ferma)
        self.assertTrue(fonte.pronta.wait(3))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            for riga in ESEMPI.read_bytes().splitlines():
                s.sendto(riga, ("127.0.0.1", porta))
            s.sendto(b"spazzatura", ("127.0.0.1", porta))
            s.sendto(js8("CLOSE"), ("127.0.0.1", porta))
            s.settimeout(1)
            with self.assertRaises(TimeoutError):
                s.recvfrom(1024)
        self.assertEqual(raccolta.pacchetti[-1].eventi, (Chiusura(),))

    def test_porta_occupata_segnalata(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as occupante:
            occupante.bind(("127.0.0.1", 0))
            raccolta = Raccoglitore()
            fonte = FonteJS8Call({"indirizzo": "127.0.0.1", "porta": occupante.getsockname()[1]}, raccolta)
            with self.assertLogs("stazione.fonti.js8call", "ERROR"):
                fonte.start()
                fonte.join(0.5)
            fonte.ferma()
            fonte.join(3)
        self.assertIn("non disponibile", raccolta.errori[0])
