#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later
"""Nasconde il puntatore in labwc, lasciando intatto il resto di rc.xml (es. il touch).

    puntatore.py nascondi [FILE]     salva una copia, poi aggiunge le due voci
    puntatore.py ripristina [FILE]   toglie solo cio' che ha aggiunto questo programma

FILE predefinito: ~/.config/labwc/rc.xml. Ha effetto al prossimo accesso al desktop.
"""

import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

INIZIO, FINE = "<!-- js8-field-dashboard: inizio -->", "<!-- js8-field-dashboard: fine -->"
VOCI = "<hideCursor>yes</hideCursor><hideCursorDelay>1000</hideCursorDelay>"


def _nascosto(testo):
    return any(e.tag.rsplit("}", 1)[-1] == "hideCursor" and e.text == "yes" for e in ET.fromstring(testo.encode()).iter())


def nascondi(file):
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f'<?xml version="1.0"?>\n<labwc_config>\n{INIZIO}<mouse>{VOCI}</mouse>{FINE}\n</labwc_config>\n')
        return f"creato {file}"
    testo = file.read_text()
    if "hideCursor" in testo:
        return "rc.xml contiene gia' hideCursor: non lo tocco"
    nuovo, fatto = re.subn(r"<mouse\b[^>/]*>", lambda m: f"{m[0]}{INIZIO}{VOCI}{FINE}", testo, count=1)
    if not fatto:
        chiusura = testo.rindex("</")
        nuovo = f"{testo[:chiusura]}{INIZIO}<mouse>{VOCI}</mouse>{FINE}\n{testo[chiusura:]}"
    if not _nascosto(nuovo):
        raise ValueError("struttura inattesa")
    copia = file.with_name(file.name + ".prima-di-js8-field-dashboard")
    if not copia.exists():
        shutil.copy2(file, copia)
    file.write_text(nuovo)
    return f"puntatore nascosto; copia precedente in {copia}"


def ripristina(file):
    if not file.exists() or INIZIO not in file.read_text():
        return "nessuna modifica da togliere"
    file.write_text(re.sub(f"{re.escape(INIZIO)}.*?{re.escape(FINE)}\n?", "", file.read_text(), flags=re.S))
    return f"tolte le voci aggiunte a {file}"


def main():
    azioni = {"nascondi": nascondi, "ripristina": ripristina}
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in azioni:
        sys.exit(__doc__)
    file = Path(sys.argv[2]) if len(sys.argv) == 3 else Path.home() / ".config/labwc/rc.xml"
    try:
        print("  ", azioni[sys.argv[1]](file))
    except (OSError, ValueError, ET.ParseError) as e:
        sys.exit(f"rc.xml non modificato ({e}): aggiungi le voci a mano, vedi docs/LCD.md")


if __name__ == "__main__":
    main()
