# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""JS8Call: ascolto della sua API JSON via UDP.

E' JS8Call a spedire i datagrammi; questo modulo riceve e basta. Non esiste,
di proposito, alcun codice che scriva verso JS8Call.

Formato verificato sui sorgenti 2.2.0 (Raspberry Pi OS "trixie") e 3.0.x.
Differenza utile: in RX.DIRECTED la 2.2.0 premette "MITTENTE: " al testo, la 3.0 no.
"""

import json
import logging
import re
import socket
import threading

from ..eventi import Ascolto, Chiusura, Contatto, Frequenza, Pacchetto, Ptt

log = logging.getLogger(__name__)

NOME = "JS8Call"
MODO = "JS8"
FINE_MESSAGGIO = "\u2662"  # simbolo che JS8Call aggiunge in coda all'ultimo pezzo
COMANDI_HEARTBEAT = {"HB", "HEARTBEAT"}

_NOMINATIVO = r"[A-Z0-9/]{3,}"
_INTESTAZIONE = re.compile(rf"^\s*({_NOMINATIVO}):\s*(?:(@?[A-Z0-9/]{{2,}})(?:\s|$))?")
_LOCATORE = re.compile(r"^[A-R]{2}[0-9]{2}(?:[A-X]{2}(?:[0-9]{2})?)?$")
_LOCATORE_HB = re.compile(r"\b(?:HB|HEARTBEAT)\s+([A-R]{2}[0-9]{2})\b")


def _intero(valore):
    if isinstance(valore, bool) or not isinstance(valore, (int, float, str)):
        return None
    try:
        return int(valore)
    except (ValueError, OverflowError):
        return None


def _testo(valore, massimo=300):
    """Testo ricevuto via radio: non fidarsi. Via i caratteri di controllo e il superfluo."""
    if not isinstance(valore, str):
        return ""
    pulito = "".join(c if c.isprintable() else " " for c in valore[:2000])
    return " ".join(pulito.replace(FINE_MESSAGGIO, " ").split())[:massimo]


def _nominativo(valore):
    return _testo(valore, 20).upper() or None


def _locatore(valore):
    testo = _testo(valore, 10).upper()
    return testo if _LOCATORE.match(testo) else None


def _ascolto(tipo, valore, p):
    comuni = {"snr": _intero(p.get("SNR")), "offset_hz": _intero(p.get("OFFSET")),
              "utc_ms": _intero(p.get("UTC"))}
    if tipo == "RX.SPOT":
        chi = _nominativo(p.get("CALL"))
        return Ascolto("spot", chi, locatore=_locatore(p.get("GRID")), **comuni) if chi else None

    if tipo == "RX.DIRECTED":
        da, a = _nominativo(p.get("FROM")), _nominativo(p.get("TO"))
        testo = _testo(valore) or _testo(p.get("TEXT"))
        if da and testo.upper().startswith(da + ":"):
            testo = testo[len(da) + 1:].strip()
        hb = a == "@HB" or _testo(p.get("CMD")).upper() in COMANDI_HEARTBEAT
        return Ascolto("messaggio", da, a, testo, hb, _locatore(p.get("GRID")), **comuni)

    testo = _testo(valore)  # RX.ACTIVITY: un pezzo di messaggio
    if not testo:
        return None
    trovato = _INTESTAZIONE.match(testo)
    if not trovato:
        return Ascolto("frammento", testo=testo, **comuni)
    da, a = trovato.groups()
    hb = a == "@HB" or a in COMANDI_HEARTBEAT
    griglia = _LOCATORE_HB.search(testo) if hb else None
    return Ascolto("frammento", da, a, testo.split(":", 1)[1].strip(), hb,
                   griglia.group(1) if griglia else None, **comuni)


def interpreta(dati):
    """Traduce un datagramma in Pacchetto. None se non e' un messaggio JS8Call valido."""
    try:
        messaggio = json.loads(dati)
    except (ValueError, UnicodeDecodeError, RecursionError):
        return None
    if not isinstance(messaggio, dict) or not isinstance(messaggio.get("type"), str):
        return None
    tipo, valore = messaggio["type"], messaggio.get("value")
    p = messaggio.get("params")
    p = p if isinstance(p, dict) else {}

    if tipo == "CLOSE":
        eventi = [Chiusura()]
    else:
        versione = _testo(p.get("VERSION"), 30) if tipo == "PING" else ""
        eventi = [Contatto(versione or None)]
        if tipo in ("STATION.STATUS", "RIG.FREQ", "RX.ACTIVITY", "RX.DIRECTED", "RX.SPOT"):
            dial = _intero(p.get("DIAL"))
            if dial is not None:  # zero = JS8Call non conosce la frequenza
                eventi.append(Frequenza(max(dial, 0)))
        if tipo == "RIG.PTT" and isinstance(p.get("PTT"), bool):
            eventi.append(Ptt(p["PTT"]))
        if tipo in ("RX.ACTIVITY", "RX.DIRECTED", "RX.SPOT"):
            ascolto = _ascolto(tipo, valore, p)
            if ascolto:
                eventi.append(ascolto)
    return Pacchetto(NOME, MODO, p.get("SIM") is True, tuple(eventi))


class FonteJS8Call(threading.Thread):
    """Ascolta la porta UDP e consegna i pacchetti allo stato. Non risponde mai."""

    def __init__(self, config, stato):
        super().__init__(name="js8call", daemon=True)
        self._indirizzo = (config["indirizzo"], config["porta"])
        self._stato = stato
        self._ferma = threading.Event()
        self.pronta = threading.Event()

    def ferma(self):
        self._ferma.set()

    def run(self):
        while not self._ferma.is_set():
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.bind(self._indirizzo)
                    s.settimeout(0.5)
                    self._stato.errore_fonte(None)
                    self.pronta.set()
                    log.info("in ascolto dell'API JS8Call su udp://%s:%d", *self._indirizzo)
                    self._ricevi(s)
            except OSError as e:
                self._stato.errore_fonte(f"Porta UDP {self._indirizzo[1]} non disponibile")
                log.error("ascolto JS8Call non riuscito: %s; riprovo fra 10 s", e)
                self._ferma.wait(10)

    def _ricevi(self, s):
        while not self._ferma.is_set():
            try:
                dati, _ = s.recvfrom(65535)
            except TimeoutError:
                continue
            pacchetto = interpreta(dati)
            if pacchetto is None:
                log.debug("datagramma non valido ignorato (%d byte)", len(dati))
            else:
                self._stato.ricevi(pacchetto)
