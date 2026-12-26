# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

import json

from stazione import config
from stazione.fonti.js8call import interpreta
from stazione.stato import Stato

MIO = "N0CALL"
UTC0 = 1_798_300_000  # 2026-12-26
SISTEMA_OK = {"qdx": "COLLEGATO", "ethernet": "COLLEGATA", "ntp": "SINCRONIZZATA",
              "programma_aperto_da_s": 5}


class OrologioFinto:
    def __init__(self):
        self.t = 1000.0

    def mono(self):
        return self.t

    def utc(self):
        return UTC0 + self.t - 1000

    def scarto_locale(self, epoca):
        return 3600


def js8(tipo, valore="", **params):
    return json.dumps({"type": tipo, "value": valore, "params": {"_ID": -1, **params}}).encode()


class Banco:
    """Stato + orologio finto + scorciatoie."""

    def __init__(self, **modifiche):
        self.config = config.carica(config.ESEMPIO)
        self.config["simulazione"]["accetta"] = True
        for sezione, valori in modifiche.items():
            self.config[sezione].update(valori)
        self.orologio = OrologioFinto()
        self.stato = Stato(self.config, self.orologio)

    def ms(self):
        return int(self.orologio.utc() * 1000)

    def manda(self, tipo, valore="", **params):
        self.stato.ricevi(interpreta(js8(tipo, valore, **params)))

    def ping(self, **params):
        self.manda("PING", NAME="JS8Call", VERSION="2.2.0", UTC=self.ms(), **params)

    def diretto(self, da, a, cmd, testo="", offset=1500, snr=-10, grid="", prefisso=True, **params):
        corpo = f"{a} {cmd} {testo}".strip()
        self.manda("RX.DIRECTED", (f"{da}: " if prefisso else "") + corpo + " \u2662 ", FROM=da, TO=a,
                   CMD=f" {cmd}", GRID=grid, TEXT=corpo, DIAL=7078000, OFFSET=offset, SNR=snr,
                   UTC=self.ms(), **params)

    def avanti(self, secondi):
        self.orologio.t += secondi

    def vedi(self, **sistema):
        return self.stato.istantanea({**SISTEMA_OK, **sistema})
