# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Eventi comuni a tutti i programmi radio.

Ogni fonte (oggi JS8Call, domani WSJT-X) traduce i propri messaggi in questi
eventi. Stato e pagina web conoscono solo questi, mai il protocollo originale.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Contatto:
    """Il programma e' vivo."""
    versione: str | None = None


@dataclass(frozen=True)
class Chiusura:
    """Il programma ha annunciato la propria chiusura."""


@dataclass(frozen=True)
class Frequenza:
    dial_hz: int


@dataclass(frozen=True)
class Ptt:
    attivo: bool


@dataclass(frozen=True)
class Ascolto:
    # "frammento": pezzo di messaggio; "messaggio": completo; "spot": solo nominativo sentito
    genere: str
    nominativo: str | None = None
    destinatario: str | None = None
    testo: str = ""
    heartbeat: bool = False
    locatore: str | None = None
    snr: int | None = None
    offset_hz: int | None = None
    utc_ms: int | None = None


@dataclass(frozen=True)
class Pacchetto:
    """Cio' che una fonte consegna allo stato."""
    fonte: str          # nome mostrato, es. "JS8Call"
    modo: str           # es. "JS8", "FT8"
    simulato: bool
    eventi: tuple
