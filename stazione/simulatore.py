# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Simulatore: spedisce alla dashboard messaggi nel formato di JS8Call, marcati come finti.

Ogni messaggio porta "SIM": true, che JS8Call non usa mai: la dashboard mostra
percio' la scritta DATI SIMULATI. I nominativi SIM... non esistono.
Parla solo con questo computer, mai con JS8Call o con la radio.

    python3 -m stazione --demo [--scenario tx]     dashboard e simulatore insieme
    python3 -m stazione.simulatore                 verso una dashboard gia' avviata

Nel secondo caso la dashboard deve avere [simulazione] accetta = true: per
impostazione predefinita i dati simulati vengono ignorati.
"""

import argparse
import json
import socket
import time

SCENARI = ("ciclo", "rx", "tx", "ptt-bloccato", "chiuso", "muto")
DIAL = 7_078_000


class Simulatore:
    def __init__(self, porta, nominativo, attesa=time.sleep):
        self._destinazione = ("127.0.0.1", porta)
        self._mio = nominativo
        self._attesa = attesa
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def invia(self, tipo, valore="", **parametri):
        corpo = {"type": tipo, "value": valore, "params": {"_ID": -1, **parametri, "SIM": True}}
        try:
            self._socket.sendto(json.dumps(corpo).encode(), self._destinazione)
        except ConnectionRefusedError:
            pass  # dashboard non ancora avviata

    def chiudi(self):
        self._socket.close()

    def ping(self):
        self.invia("PING", NAME="JS8Call", VERSION="simulatore", UTC=int(time.time() * 1000))

    def frequenza(self):
        self.invia("RIG.FREQ", BAND="40m", DIAL=DIAL, FREQ=DIAL + 1500, OFFSET=1500)

    def ptt(self, attivo):
        self.invia("RIG.PTT", "on" if attivo else "off", PTT=attivo, UTC=int(time.time() * 1000))

    def trasmissione(self, da, a, comando, offset, snr, griglia="", testo=""):
        """Stessa sequenza di JS8Call: pezzo ricevuto, messaggio completo, spot."""
        radio = {"DIAL": DIAL, "OFFSET": offset, "FREQ": DIAL + offset, "SNR": snr}
        ora = {"UTC": int(time.time() * 1000), "SPEED": 0, "TDRIFT": 0.1}
        intero = " ".join(f"{da}: {a} {comando} {griglia} {testo}".split())
        self.invia("RX.ACTIVITY", intero[:24], **radio, **ora)
        if len(intero) > 24:
            self.invia("RX.ACTIVITY", intero[24:] + " \u2662 ", **radio, **ora)
        self.invia("RX.DIRECTED", intero + " \u2662 ", **radio, **ora, FROM=da, TO=a,
                   CMD=f" {comando}", GRID=f" {griglia}" if griglia else "", EXTRA="", TEXT=testo)
        self.invia("RX.SPOT", **radio, CALL=da, GRID=f" {griglia}" if griglia else "")

    def ascolti(self):
        m = self._mio
        return (
            ("SIM01A", "@HB", "HEARTBEAT", 850, -14, "AA11"),
            ("SIM02B", "SIM05E", "SNR", 1210, -8, "", "-11"),
            ("SIM03C", m, "HEARTBEAT SNR", 1545, -17, "", "-19"),
            ("SIM04D", "@ALLCALL", "CQ CQ CQ", 1980, 3, "BB22"),
            ("SIM05E", m, "MSG", 1330, -5, "", "MESSAGGIO DI PROVA SIMULATO"),
            ("SIM06F", "@HB", "HEARTBEAT", 640, -21, "CC33"),
        )

    def pausa(self, secondi):
        """Attende tenendo vivo il contatto come fa JS8Call (un PING ogni 15 s)."""
        while secondi > 0:
            self._attesa(min(secondi, 15))
            secondi -= 15
            self.ping()


def esegui(scenario="ciclo", nominativo="N0CALL", porta=2242):
    s = Simulatore(porta, nominativo)
    s.ping()
    s.frequenza()
    if scenario in ("chiuso", "muto"):
        for ascolto in s.ascolti():
            s.trasmissione(*ascolto)
        if scenario == "chiuso":
            s.invia("CLOSE")
        s.chiudi()
        return  # "muto": la dashboard se ne accorge dopo 40 s
    if scenario == "ptt-bloccato":
        s.ptt(True)
        while True:
            s.pausa(15)
    while True:
        if scenario in ("ciclo", "rx"):
            for ascolto in s.ascolti():
                s.trasmissione(*ascolto)
                s.pausa(6)
        if scenario in ("ciclo", "tx"):
            s.ptt(True)
            s.pausa(13)
            s.ptt(False)
            s.pausa(4)
        if scenario == "ciclo":
            s.invia("CLOSE")
            time.sleep(10)
            s.ping()
            s.frequenza()


def main():
    p = argparse.ArgumentParser(prog="stazione.simulatore", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scenario", choices=SCENARI, default="ciclo")
    p.add_argument("--nominativo", default="N0CALL")
    p.add_argument("--porta", type=int, default=2242)
    o = p.parse_args()
    print(f"Simulatore: scenario '{o.scenario}' verso 127.0.0.1:{o.porta}. Ctrl+C per fermare.")
    print("Se la dashboard non cambia: serve [simulazione] accetta = true nella sua configurazione.")
    try:
        esegui(o.scenario, o.nominativo, o.porta)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
