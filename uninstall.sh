#!/bin/bash
# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later
# Rimuove cio' che install.sh ha messo e ripristina i file che aveva salvato.
#
#   ./uninstall.sh --dry-run               mostra cosa farebbe
#   sudo ./uninstall.sh                    rimuove; conserva configurazione e pacchetti
#   sudo ./uninstall.sh --tutto            rimuove anche configurazione, log e password VNC
set -euo pipefail
export LC_ALL=C.UTF-8

R=${STAZIONE_RADICE:-}
STATO=/var/lib/stazione
BACKUP=/var/backups/stazione
SIMULA=0 TUTTO=0 UTENTE=${SUDO_USER:-$(id -un)}

while [ $# -gt 0 ]; do
    case $1 in
        --dry-run) SIMULA=1 ;;
        --tutto) TUTTO=1 ;;
        --utente) UTENTE=${2:?manca il nome utente}; shift ;;
        -h|--help) sed -n '4,8p' "$0"; exit 0 ;;
        *) echo "Opzione sconosciuta: $1" >&2; exit 2 ;;
    esac
    shift
done

passo() { printf '\n== %s\n' "$*"; }
fai() {
    printf '   %s\n' "$*"
    [ "$SIMULA" = 1 ] || "$@"
}
sistema() {
    if [ -n "$R" ]; then printf '   (saltato nei test) %s\n' "$*"; else fai "$@"; fi
}

if [ "$SIMULA" = 0 ] && [ -z "$R" ] && [ "$(id -u)" != 0 ]; then
    echo "ERRORE: serve sudo (oppure usa --dry-run)" >&2
    exit 1
fi
[ -d "$R$STATO" ] || { echo "La dashboard non risulta installata: nulla da fare."; exit 0; }
CASA=$(getent passwd "$UTENTE" | cut -d: -f6)

passo "Fermo i servizi"
sistema systemctl disable --now stazione-dashboard.service || true
sistema systemctl --user --machine="$UTENTE@" disable --now stazione-radio.service || true
sistema systemctl --user --machine="$UTENTE@" stop stazione-kiosk.service || true

if [ -f "$R$STATO/puntatore" ]; then
    passo "Ripristino il puntatore"
    while IFS= read -r f; do
        if [ -n "$R" ]; then
            fai python3 "$R/opt/stazione/sistema/puntatore.py" ripristina "$R$f"
        else
            fai runuser -u "$UTENTE" -- python3 /opt/stazione/sistema/puntatore.py ripristina "$f" || true
        fi
    done <"$R$STATO/puntatore"
fi

passo "Rimuovo i file installati"
if [ -f "$R$STATO/file" ]; then
    while IFS= read -r f; do fai rm -f -- "$R$f"; done <"$R$STATO/file"
fi
fai rm -rf "$R/opt/stazione"

passo "Ripristino i file originali"
if [ -f "$R$STATO/backup" ]; then
    while IFS= read -r f; do fai install -D -p -m 644 "$R$BACKUP$f" "$R$f"; done <"$R$STATO/backup"
else
    echo "   nessun file preesistente era stato sostituito"
fi
if [ -f "$STATO/blanking" ] && [ -z "$R" ]; then
    # get_blanking: 0 = attivo, 1 = disattivato; do_blanking usa gli stessi valori.
    fai env SUDO_USER="$UTENTE" raspi-config nonint do_blanking "$(cat "$STATO/blanking")" || true
fi
if [ -f "$STATO/linger" ] && [ -z "$R" ]; then fai loginctl disable-linger "$UTENTE" || true; fi
sistema systemctl daemon-reload
sistema systemctl --user --machine="$UTENTE@" daemon-reload || true

if [ -f "$R$STATO/pacchetti" ]; then
    passo "Pacchetti aggiunti dall'installazione (NON rimossi)"
    echo "   Se non ti servono piu':"
    echo "   sudo apt remove $(tr '\n' ' ' <"$R$STATO/pacchetti")"
fi

if [ "$TUTTO" = 1 ]; then
    passo "Configurazione, log e password"
    fai rm -rf "$R/etc/stazione" "$R$CASA/.config/stazione"
    sistema systemctl stop systemd-journald@stazione.service systemd-journald@stazione.socket \
        systemd-journald-varlink@stazione.socket || true
    [ -n "$R" ] || fai find /var/log/journal -maxdepth 1 -name '*.stazione' -exec rm -rf {} +
    fai rm -rf "$R$BACKUP"
else
    echo
    echo "   Conservati: /etc/stazione, ~/.config/stazione, $BACKUP (per eliminarli: --tutto)"
fi
fai rm -rf "$R$STATO"
echo
if [ "$SIMULA" = 1 ]; then echo "Era una prova: nulla e' stato modificato."; else echo "Disinstallazione completata."; fi
