# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""Fonti dati radio: una per programma. Vedi docs/ARCHITETTURA.md per aggiungerne."""

from .js8call import FonteJS8Call


def crea_fonti(config, stato):
    """Unico punto da estendere quando si aggiunge un programma (es. WSJT-X)."""
    fonti = []
    if config["js8call"]["abilitato"]:
        fonti.append(FonteJS8Call(config["js8call"], stato))
    return fonti
