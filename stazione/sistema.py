# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Stato del Raspberry: solo letture. La porta seriale del QDX non viene mai aperta."""

import ctypes
import threading
import time
from pathlib import Path

PROCESSI = {"js8call"}
INTERVALLO_S = 5


class Sistema(threading.Thread):
    def __init__(self, config, radice="/", mono=time.monotonic):
        super().__init__(name="sistema", daemon=True)
        self._radice = Path(radice)
        self._interfaccia = config["interfaccia_ethernet"]
        self._nome_qdx = config["nome_usb_qdx"].lower()
        self._mono = mono
        self._processo_da = None
        self._dati = {}

    def run(self):
        while True:
            self.aggiorna()
            time.sleep(INTERVALLO_S)

    def aggiorna(self):
        aperto = self.programma_aperto()
        if not aperto:
            self._processo_da = None
        elif self._processo_da is None:
            self._processo_da = self._mono()
        self._dati = {
            "qdx": self.qdx(),
            "ethernet": self.ethernet(),
            "ntp": self.ntp(),
            "programma_aperto_da_s": self._mono() - self._processo_da if aperto else None,
        }

    def leggi(self):
        return self._dati

    def qdx(self):
        """Legge i nomi dei dispositivi USB gia' noti al kernel."""
        dispositivi = self._radice / "sys/bus/usb/devices"
        if not dispositivi.is_dir():
            return "SCONOSCIUTO"
        for nome in dispositivi.glob("*/product"):
            try:
                if self._nome_qdx in nome.read_text(errors="replace").lower():
                    return "COLLEGATO"
            except OSError:
                continue  # scollegato proprio ora
        return "ASSENTE"

    def ethernet(self):
        reti = self._radice / "sys/class/net"
        if not reti.is_dir():
            return "SCONOSCIUTO"
        if not (reti / self._interfaccia).exists():
            return "ASSENTE"
        try:
            return "COLLEGATA" if (reti / self._interfaccia / "carrier").read_text().strip() == "1" \
                else "SCOLLEGATA"
        except OSError:
            return "SCOLLEGATA"  # il kernel rifiuta la lettura a interfaccia spenta

    def ntp(self):
        """Chiede al kernel se l'orologio e' disciplinato: stesso criterio di timedatectl.

        adjtimex con modes=0 legge soltanto e non richiede privilegi.
        """
        if ctypes.sizeof(ctypes.c_long) != 8:
            return "SCONOSCIUTO"
        timex = (ctypes.c_long * 64)()  # struct timex: maxerror e' il quarto campo da 8 byte
        try:
            if ctypes.CDLL(None).adjtimex(timex) < 0:
                return "SCONOSCIUTO"
        except (AttributeError, OSError, TypeError):
            return "SCONOSCIUTO"  # non e' Linux
        return "SINCRONIZZATA" if timex[3] < 16_000_000 else "NON SINCRONIZZATA"

    def programma_aperto(self):
        for comm in (self._radice / "proc").glob("[0-9]*/comm"):
            try:
                if comm.read_text(errors="replace").strip().lower() in PROCESSI:
                    return True
            except OSError:
                continue
        return False
