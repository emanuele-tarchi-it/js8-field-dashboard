# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Stato generale, ultimi ascolti, messaggi diretti, dati scaduti, reale/simulato."""

import os
import time
import unittest

from stazione import config
from stazione.stato import Orologio

from .aiuti import MIO, Banco


class StatoGenerale(unittest.TestCase):
    def setUp(self):
        self.b = Banco()

    def codice(self, **sistema):
        return self.b.vedi(**sistema)["stato"]["codice"]

    def test_mai_ricevuto_nulla(self):
        v = self.b.vedi(programma_aperto_da_s=None)
        self.assertEqual(v["stato"]["codice"], "IN ATTESA")
        self.assertIn("non attivo", v["stato"]["motivo"])
        self.assertEqual((v["modo"], v["frequenza"], v["dati"]["origine"]), ("NESSUNO", None, "ASSENTE"))

    def test_programma_aperto_ma_api_muta(self):
        self.assertEqual(self.codice(programma_aperto_da_s=10), "IN ATTESA")
        v = self.b.vedi(programma_aperto_da_s=60)
        self.assertEqual(v["stato"]["codice"], "ERRORE")
        self.assertIn("API muta", v["stato"]["motivo"])

    def test_rx_tx_rx(self):
        self.b.ping()
        self.assertEqual(self.codice(), "RX")
        self.assertEqual(self.b.vedi()["modo"], "JS8")
        self.b.manda("RIG.PTT", PTT=True)
        self.assertEqual(self.codice(), "TX")
        self.b.manda("RIG.PTT", PTT=False)
        self.assertEqual(self.codice(), "RX")

    def test_tx_prevale_su_qdx_assente(self):
        self.b.ping()
        self.b.manda("RIG.PTT", PTT=True)
        self.assertEqual(self.codice(qdx="ASSENTE"), "TX")

    def test_ptt_bloccato(self):
        self.b.manda("RIG.PTT", PTT=True)
        for _ in range(7):
            self.b.avanti(15)
            self.b.ping()
        v = self.b.vedi()
        self.assertEqual(v["stato"]["codice"], "ERRORE")
        self.assertIn("PTT attivo da 105 s", v["stato"]["motivo"])

    def test_contatto_perso_in_tx(self):
        self.b.manda("RIG.PTT", PTT=True)
        self.b.avanti(41)
        self.assertIn("durante la TX", self.b.vedi()["stato"]["motivo"])
        self.b.ping()  # JS8Call riavviato
        self.assertEqual(self.codice(), "RX")

    def test_qdx_assente(self):
        self.b.ping()
        self.assertEqual(self.codice(qdx="ASSENTE"), "ERRORE")
        self.assertEqual(self.codice(qdx="SCONOSCIUTO"), "RX")

    def test_contatto_scaduto(self):
        self.b.ping()
        self.b.avanti(40)
        self.assertEqual(self.codice(), "RX")
        self.b.avanti(1)
        v = self.b.vedi(programma_aperto_da_s=None)
        self.assertEqual((v["stato"]["codice"], v["modo"]), ("IN ATTESA", "NESSUNO"))
        self.assertIn("non risponde", v["stato"]["motivo"])

    def test_chiusura(self):
        self.b.ping()
        self.b.manda("RIG.PTT", PTT=True)
        self.b.manda("CLOSE")
        v = self.b.vedi()
        self.assertEqual((v["stato"]["codice"], v["stato"]["motivo"]), ("IN ATTESA", "JS8Call chiuso"))

    def test_errore_fonte(self):
        self.b.stato.errore_fonte("Porta UDP 2242 non disponibile")
        self.assertEqual(self.codice(), "ERRORE")


class Frequenza(unittest.TestCase):
    def test_banda_e_storicizzazione(self):
        b = Banco()
        for hz, nome in ((3578000, "80 m"), (7078000, "40 m"), (10130000, "30 m"), (14078000, "20 m")):
            b.manda("RIG.FREQ", DIAL=hz)
            f = b.vedi()["frequenza"]
            self.assertEqual((f["dial_hz"], f["banda"], f["attuale"]), (hz, nome, True))
        b.manda("CLOSE")
        self.assertFalse(b.vedi()["frequenza"]["attuale"])
        b.ping()
        self.assertIsNone(b.vedi()["frequenza"], "una nuova sessione non eredita la frequenza")

    def test_zero_significa_assente(self):
        b = Banco()
        b.manda("STATION.STATUS", DIAL=0)
        self.assertIsNone(b.vedi()["frequenza"])


class Ascolti(unittest.TestCase):
    def setUp(self):
        self.b = Banco()

    def ascolti(self):
        return self.b.vedi()["ascolti"]

    def test_massimo_cinque_dal_piu_recente(self):
        for i in range(8):
            self.b.diretto(f"TST{i}A", "TST9Z", "SNR", offset=500 + 100 * i)
            self.b.avanti(1)
        self.assertEqual([a["nominativo"] for a in self.ascolti()], [f"TST{i}A" for i in (7, 6, 5, 4, 3)])

    def test_categorie(self):
        self.b.diretto("TST1A", MIO, "SNR", "-12", offset=500)
        self.b.diretto("TST2A", f"{MIO}/P", "MSG", "CIAO", offset=700)
        self.b.diretto("TST3A", "@HB", "HEARTBEAT", grid=" BB22", offset=900)
        self.b.diretto("TST4A", "TST9Z", "SNR", offset=1100)
        self.b.diretto("TST5A", MIO, "HEARTBEAT SNR", "-3", offset=1300)
        self.assertEqual([a["categoria"] for a in self.ascolti()],
                         ["DIRETTO", "GENERALE", "HEARTBEAT", "DIRETTO", "DIRETTO"])
        self.assertEqual(self.ascolti()[-1]["testo"], "SNR -12")

    def test_nominativo_simile_non_e_diretto(self):
        self.b.diretto("TST1A", MIO + "X", "SNR")
        self.assertEqual(self.ascolti()[0]["categoria"], "GENERALE")

    def test_una_trasmissione_una_voce(self):
        radio = {"DIAL": 7078000, "OFFSET": 1500, "SNR": -9}
        self.b.manda("RX.ACTIVITY", f"TST1A: {MIO} MSG CIAO", **radio, UTC=self.b.ms())
        parziale = self.ascolti()[0]
        self.assertEqual((parziale["categoria"], parziale["completo"]), ("DIRETTO", False))
        self.b.avanti(15)
        self.b.manda("RX.ACTIVITY", " COME VA \u2662 ", **{**radio, "OFFSET": 1503}, UTC=self.b.ms())
        self.assertEqual(self.ascolti()[0]["testo"], "MSG CIAO COME VA")
        self.b.diretto("TST1A", MIO, "MSG", "CIAO COME VA")
        self.b.manda("RX.SPOT", CALL="TST1A", GRID=" BB22", **radio)
        self.assertEqual(len(self.ascolti()), 1)
        a = self.ascolti()[0]
        self.assertEqual((a["testo"], a["locatore"], a["completo"]), ("MSG CIAO COME VA", "BB22", True))

    def test_trasmissioni_distinte_restano_distinte(self):
        self.b.diretto("TST1A", MIO, "SNR", offset=1500)
        self.b.diretto("TST2A", MIO, "SNR", offset=1505)
        self.b.avanti(60)
        self.b.diretto("TST1A", MIO, "SNR", offset=1500)
        self.assertEqual(len(self.ascolti()), 3)

    def test_spot_isolato_e_snr_assente(self):
        self.b.manda("RX.SPOT", CALL="TST1A", OFFSET=900)
        a = self.ascolti()[0]
        self.assertEqual((a["testo"], a["snr"], a["locatore"]), ("sentito", None, None))

    def test_scaduti_per_eta(self):
        self.b.diretto("TST1A", MIO, "SNR")
        self.b.avanti(15 * 60 + 1)
        self.b.diretto("TST2A", MIO, "SNR")
        self.assertEqual([a["storico"] for a in self.ascolti()], [False, True])

    def test_storici_se_js8call_tace_o_chiude(self):
        self.b.diretto("TST1A", MIO, "SNR")
        self.assertFalse(self.ascolti()[0]["storico"])
        self.b.avanti(41)
        self.assertTrue(self.ascolti()[0]["storico"])
        self.b.ping()
        self.b.manda("CLOSE")
        self.assertEqual([a["storico"] for a in self.ascolti()], [True])

    def test_utc_di_js8call_solo_se_plausibile(self):
        self.b.manda("RX.ACTIVITY", "TST1A: X", OFFSET=100, UTC=self.b.ms() - 20_000)
        self.b.manda("RX.ACTIVITY", "TST2A: X", OFFSET=900, UTC=0)
        self.assertEqual([a["utc"][11:19] for a in self.ascolti()], ["15:46:40", "15:46:20"])


class RealeOSimulato(unittest.TestCase):
    def test_simulato_marcato_e_qdx_assente_non_e_errore(self):
        b = Banco()
        b.diretto("SIM01A", MIO, "SNR", SIM=True)
        v = b.vedi(qdx="ASSENTE")
        self.assertEqual((v["dati"]["origine"], v["ascolti"][0]["origine"], v["stato"]["codice"]),
                         ("SIMULATO", "SIMULATO", "RX"))

    def test_mai_mescolati_e_radio_vera_ha_precedenza(self):
        b = Banco()
        b.diretto("SIM01A", MIO, "SNR", SIM=True)
        b.diretto("TST1A", MIO, "SNR")
        b.diretto("SIM02B", MIO, "SNR", SIM=True)
        v = b.vedi()
        self.assertEqual([a["nominativo"] for a in v["ascolti"]], ["TST1A"])
        self.assertEqual(v["dati"]["origine"], "REALE")

    def test_simulati_ignorati_per_impostazione_predefinita(self):
        self.assertFalse(config.carica(config.ESEMPIO)["simulazione"]["accetta"])
        b = Banco(simulazione={"accetta": False})
        b.ping(SIM=True)
        self.assertEqual(b.vedi()["dati"]["origine"], "ASSENTE")


class OraLocale(unittest.TestCase):
    def test_fuso_del_sistema_con_ora_legale(self):
        prima = os.environ.get("TZ")
        self.addCleanup(time.tzset)
        self.addCleanup(lambda: os.environ.pop("TZ") if prima is None else os.environ.update(TZ=prima))
        inverno, estate = 1_798_300_000, 1_814_000_000
        for fuso, atteso in (("CET-1CEST,M3.5.0,M10.5.0/3", (3600, 7200)), ("UTC0", (0, 0)), ("EST5", (-18000, -18000))):
            os.environ["TZ"] = fuso
            time.tzset()
            self.assertEqual((Orologio.scarto_locale(inverno), Orologio.scarto_locale(estate)), atteso)

    def test_istantanea(self):
        v = Banco().vedi()
        self.assertEqual((v["utc"][11:19], v["scarto_locale_s"]), ("15:46:40", 3600))
