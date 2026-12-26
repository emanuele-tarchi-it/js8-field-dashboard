# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Configurazione: valori di config.example.toml, sovrascritti dal file locale."""

import ipaddress
import tomllib
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
ESEMPIO = RADICE / "config.example.toml"
PERCORSI_LOCALI = (RADICE / "config.local.toml", Path("/etc/stazione/config.toml"))


class ErroreConfigurazione(ValueError):
    pass


def _leggi(percorso):
    try:
        with open(percorso, "rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise ErroreConfigurazione(f"{percorso}: {e}") from e


def carica(percorso=None):
    """Restituisce un dizionario {sezione: {chiave: valore}} gia' validato."""
    config = _leggi(ESEMPIO)
    if percorso is None:
        percorso = next((p for p in PERCORSI_LOCALI if p.exists()), None)
    if percorso is not None:
        for sezione, valori in _leggi(percorso).items():
            if sezione not in config or not isinstance(valori, dict):
                raise ErroreConfigurazione(f"{percorso}: sezione sconosciuta [{sezione}]")
            for chiave, valore in valori.items():
                atteso = config[sezione].get(chiave)
                if atteso is None:
                    raise ErroreConfigurazione(f"{percorso}: voce sconosciuta {sezione}.{chiave}")
                if type(valore) is not type(atteso):
                    raise ErroreConfigurazione(
                        f"{percorso}: {sezione}.{chiave} deve essere come nell'esempio ({atteso!r})")
                config[sezione][chiave] = valore
    _valida(config)
    return config


def _valida(config):
    for sezione in ("web", "js8call"):
        if not 1 <= config[sezione]["porta"] <= 65535:
            raise ErroreConfigurazione(f"{sezione}.porta fuori intervallo")
    for sezione, chiave in (("js8call", "scadenza_contatto_s"), ("js8call", "ptt_massimo_s"),
                            ("ascolti", "scadenza_minuti")):
        if config[sezione][chiave] <= 0:
            raise ErroreConfigurazione(f"{sezione}.{chiave} deve essere maggiore di zero")
    try:
        for rete in config["web"]["reti_consentite"]:
            ipaddress.ip_network(rete)
    except ValueError as e:
        raise ErroreConfigurazione(f"web.reti_consentite: {e}") from e
    # Il nome dell'interfaccia finisce in un percorso di sistema.
    if "/" in config["sistema"]["interfaccia_ethernet"]:
        raise ErroreConfigurazione("sistema.interfaccia_ethernet non valida")
    if not config["sistema"]["nome_usb_qdx"].strip():
        raise ErroreConfigurazione("sistema.nome_usb_qdx non puo' essere vuoto")
    config["stazione"]["nominativo"] = config["stazione"]["nominativo"].strip().upper()
    if not config["stazione"]["nominativo"]:
        raise ErroreConfigurazione("stazione.nominativo non puo' essere vuoto")
