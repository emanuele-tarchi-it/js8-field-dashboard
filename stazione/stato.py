# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Stato della stazione: riceve eventi, produce l'istantanea mostrata dalla dashboard."""

import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone

from .eventi import Ascolto, Chiusura, Contatto, Frequenza, Ptt

MASSIMO_ASCOLTI = 5
FINESTRA_UNIONE_S = 35     # un pezzo JS8 "slow" dura 30 s
TOLLERANZA_HZ = 10
SCARTO_UTC_MASSIMO_S = 600

BANDE = ((1_800_000, 2_000_000, "160 m"), (3_500_000, 4_000_000, "80 m"),
         (5_250_000, 5_450_000, "60 m"), (7_000_000, 7_300_000, "40 m"),
         (10_100_000, 10_150_000, "30 m"), (14_000_000, 14_350_000, "20 m"),
         (18_068_000, 18_168_000, "17 m"), (21_000_000, 21_450_000, "15 m"),
         (24_890_000, 24_990_000, "12 m"), (28_000_000, 29_700_000, "10 m"),
         (50_000_000, 54_000_000, "6 m"))


def banda(hz):
    return next((nome for da, a, nome in BANDE if da <= hz <= a), None)


class Orologio:
    """Le eta' usano il tempo monotono: il Pi non ha RTC e l'ora salta quando arriva l'NTP."""
    mono = staticmethod(time.monotonic)
    utc = staticmethod(time.time)

    @staticmethod
    def scarto_locale(epoca):
        """Secondi da sommare all'UTC secondo il fuso (e l'ora legale) del sistema."""
        return time.localtime(epoca).tm_gmtoff


def _iso(epoca):
    return datetime.fromtimestamp(epoca, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class _Voce:
    ascolto: Ascolto
    utc: float
    nato: float
    aggiornato: float


class Stato:
    def __init__(self, config, orologio=None):
        self._nominativo = config["stazione"]["nominativo"]
        self._scadenza_contatto = config["js8call"]["scadenza_contatto_s"]
        self._ptt_massimo = config["js8call"]["ptt_massimo_s"]
        self._scadenza_ascolti = config["ascolti"]["scadenza_minuti"] * 60
        self._accetta_simulati = config["simulazione"]["accetta"]
        self._orologio = orologio or Orologio()
        self._blocco = threading.Lock()
        self._errore = None
        self._azzera()

    def _azzera(self):
        self._simulato = None          # None = mai ricevuto nulla
        self._programma = self._modo = self._versione = None
        self._contatto = None          # istante monotono dell'ultimo messaggio
        self._contatto_utc = None
        self._chiuso = False
        self._frequenza = None         # (hz, utc)
        self._ptt_da = None
        self._voci = deque(maxlen=30)  # dalla piu' vecchia alla piu' recente

    # --- ingresso -------------------------------------------------------

    def errore_fonte(self, testo):
        with self._blocco:
            self._errore = testo

    def ricevi(self, pacchetto):
        with self._blocco:
            adesso = self._orologio.mono()
            if pacchetto.simulato:
                if not self._accetta_simulati:
                    return
                if self._simulato is False and self._vivo(adesso):
                    return  # la radio vera ha sempre la precedenza
            if self._simulato is not pacchetto.simulato:
                self._azzera()  # mai mescolare dati reali e simulati
                self._simulato = pacchetto.simulato
            if not self._vivo(adesso):
                # Nuova sessione dopo una chiusura o un silenzio: i vecchi valori non valgono piu'.
                self._frequenza = self._ptt_da = None
            self._programma, self._modo = pacchetto.fonte, pacchetto.modo
            self._contatto, self._contatto_utc = adesso, self._orologio.utc()
            for evento in pacchetto.eventi:
                self._applica(evento, adesso)

    def _applica(self, evento, adesso):
        match evento:
            case Chiusura():
                self._chiuso, self._ptt_da = True, None
            case Contatto(versione):
                self._chiuso = False
                self._versione = versione or self._versione
            case Frequenza(hz):
                self._frequenza = (hz, self._orologio.utc()) if hz else None
            case Ptt(True):
                self._ptt_da = adesso if self._ptt_da is None else self._ptt_da
            case Ptt(False):
                self._ptt_da = None
            case Ascolto():
                self._aggiungi(evento, adesso)

    def _aggiungi(self, nuovo, adesso):
        """Una trasmissione genera piu' messaggi (pezzi, testo completo, spot): una sola voce."""
        voce = next((v for v in reversed(self._voci) if self._stessa(v, nuovo, adesso)), None)
        if voce is None:
            utc = self._orologio.utc()
            dichiarata = (nuovo.utc_ms or 0) / 1000
            if abs(dichiarata - utc) <= SCARTO_UTC_MASSIMO_S:
                utc = dichiarata
            self._voci.append(_Voce(nuovo, utc, adesso, adesso))
            return
        v = voce.ascolto
        if nuovo.genere == "messaggio":
            fuso = {**vars(nuovo), "locatore": nuovo.locatore or v.locatore}
        elif nuovo.genere == "spot":
            fuso = {**vars(v), "nominativo": v.nominativo or nuovo.nominativo,
                    "locatore": v.locatore or nuovo.locatore,
                    "snr": nuovo.snr if v.snr is None else v.snr}
        else:
            fuso = {**vars(v), "testo": f"{v.testo} {nuovo.testo}"[-300:], "snr": nuovo.snr}
        voce.ascolto, voce.aggiornato = Ascolto(**fuso), adesso

    @staticmethod
    def _stessa(voce, nuovo, adesso):
        v = voce.ascolto
        if adesso - voce.aggiornato > FINESTRA_UNIONE_S:
            return False
        vicini = (v.offset_hz is not None and nuovo.offset_hz is not None
                  and abs(v.offset_hz - nuovo.offset_hz) <= TOLLERANZA_HZ)
        if nuovo.genere == "spot":
            return v.nominativo == nuovo.nominativo or (vicini and v.nominativo is None)
        if v.genere != "frammento" or not vicini:
            return False
        if nuovo.genere == "messaggio":
            return v.nominativo in (None, nuovo.nominativo)
        return nuovo.nominativo is None  # un pezzo con intestazione apre un messaggio nuovo

    # --- uscita ---------------------------------------------------------

    def _vivo(self, adesso):
        return (self._contatto is not None and not self._chiuso
                and adesso - self._contatto <= self._scadenza_contatto)

    def _generale(self, adesso, vivo, sistema):
        """(codice, motivo). L'ordine dei controlli e' l'ordine di gravita'."""
        nome = self._programma or "JS8Call"
        if self._errore:
            return "ERRORE", self._errore
        if not vivo:
            if self._ptt_da is not None:
                return "ERRORE", "Contatto perso durante la TX: controlla la radio"
            if (sistema.get("programma_aperto_da_s") or 0) > self._scadenza_contatto:
                return "ERRORE", f"{nome} aperto ma API muta: controlla le impostazioni"
            if self._chiuso:
                return "IN ATTESA", f"{nome} chiuso"
            if self._contatto is None:
                return "IN ATTESA", f"{nome} non attivo: nessun dato ricevuto"
            return "IN ATTESA", f"{nome} non risponde"
        if self._ptt_da is not None:
            durata = adesso - self._ptt_da
            if durata > self._ptt_massimo:
                return "ERRORE", f"PTT attivo da {int(durata)} s: controlla la radio"
            return "TX", "In trasmissione"
        if self._simulato is False and sistema.get("qdx") == "ASSENTE":
            return "ERRORE", "QDX non rilevato su USB"
        return "RX", f"{nome} attivo, non in trasmissione"

    def _categoria(self, a):
        if a.destinatario and self._nominativo in a.destinatario.split("/"):
            return "DIRETTO"
        return "HEARTBEAT" if a.heartbeat else "GENERALE"

    def _descrivi(self, voce, adesso, vivo, origine):
        a = voce.ascolto
        testo = a.testo
        # Destinatario gia' reso dalla categoria: non ripeterlo.
        for superfluo in ("@HB", self._nominativo):
            if a.destinatario == superfluo and testo.upper().startswith(superfluo):
                testo = testo[len(superfluo):].strip()
        if a.locatore and testo.endswith(" " + a.locatore):
            testo = testo[:-len(a.locatore)].strip()  # ha gia' la sua colonna
        return {
            "utc": _iso(voce.utc),
            "categoria": self._categoria(a),
            "nominativo": a.nominativo,
            "testo": testo or ("sentito" if a.genere == "spot" else ""),
            "completo": a.genere != "frammento",
            "locatore": a.locatore,
            "snr": a.snr,
            "storico": not vivo or adesso - voce.nato > self._scadenza_ascolti,
            "origine": origine,
        }

    def istantanea(self, sistema):
        with self._blocco:
            adesso, utc = self._orologio.mono(), self._orologio.utc()
            vivo = self._vivo(adesso)
            codice, motivo = self._generale(adesso, vivo, sistema)
            origine = {None: "ASSENTE", True: "SIMULATO", False: "REALE"}[self._simulato]
            frequenza = None
            if self._frequenza:
                hz, quando = self._frequenza
                frequenza = {"dial_hz": hz, "banda": banda(hz), "utc": _iso(quando), "attuale": vivo}
            recenti = list(self._voci)[-MASSIMO_ASCOLTI:][::-1]
            return {
                "utc": _iso(utc),
                "scarto_locale_s": self._orologio.scarto_locale(utc),
                "nominativo": self._nominativo,
                "stato": {"codice": codice, "motivo": motivo},
                "modo": self._modo if vivo else "NESSUNO",
                "programma": {"nome": self._programma, "attivo": vivo, "versione": self._versione},
                "frequenza": frequenza,
                "ascolti": [self._descrivi(v, adesso, vivo, origine) for v in recenti],
                "sistema": {k: sistema.get(k) for k in ("qdx", "ethernet", "ntp")},
                "dati": {
                    "origine": origine,
                    "fonte": self._programma,
                    "ultimo_utc": _iso(self._contatto_utc) if self._contatto_utc else None,
                    "eta_s": None if self._contatto is None else int(adesso - self._contatto),
                },
            }
