#!/bin/bash
# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later
# Installa JS8 Field Dashboard su Raspberry Pi OS 64-bit. Ripetibile: rieseguirlo aggiorna.
#
#   ./install.sh --dry-run          mostra cosa farebbe, senza cambiare nulla
#   sudo ./install.sh --con-js8call installa tutto, JS8Call compreso
#
# Non tocca: display LCD, /boot, rete, router, SSH, seriale e audio del QDX.
set -euo pipefail
export LC_ALL=C.UTF-8

QUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# Prefisso usato solo dai test per installare in una cartella finta.
R=${STAZIONE_RADICE:-}
DEST=/opt/stazione
STATO=/var/lib/stazione
BACKUP=/var/backups/stazione

SIMULA=0 KIOSK=1 VNC=1 JS8=0 PUNTATORE=0 UTENTE=${SUDO_USER:-$(id -un)}

aiuto() {
    cat <<'FINE'
Uso: sudo ./install.sh [opzioni]
  --dry-run        mostra le operazioni senza eseguirle (non serve sudo)
  --con-js8call    installa anche JS8Call dai repository
  --senza-kiosk    non aprire la dashboard a tutto schermo all'avvio
  --senza-vnc      non creare il desktop virtuale per JS8Call
  --nascondi-puntatore  nasconde il puntatore nel desktop labwc (con copia di rc.xml)
  --utente NOME    utente del desktop (predefinito: chi lancia sudo)
FINE
}

while [ $# -gt 0 ]; do
    case $1 in
        --dry-run) SIMULA=1 ;;
        --con-js8call) JS8=1 ;;
        --senza-kiosk) KIOSK=0 ;;
        --senza-vnc) VNC=0 ;;
        --nascondi-puntatore) PUNTATORE=1 ;;
        --utente) UTENTE=${2:?manca il nome utente}; shift ;;
        -h|--help) aiuto; exit 0 ;;
        *) echo "Opzione sconosciuta: $1" >&2; aiuto >&2; exit 2 ;;
    esac
    shift
done

passo() { printf '\n== %s\n' "$*"; }
avviso() { printf '   ATTENZIONE: %s\n' "$*"; }
errore() { printf 'ERRORE: %s\n' "$*" >&2; exit 1; }

# Esegue un comando, oppure lo mostra soltanto.
fai() {
    printf '   %s\n' "$*"
    [ "$SIMULA" = 1 ] || "$@"
}
# Come fai, ma solo sul sistema vero (non nella cartella finta dei test).
sistema() {
    if [ -n "$R" ]; then printf '   (saltato nei test) %s\n' "$*"; else fai "$@"; fi
}
utente_systemctl() {
    sistema systemctl --user --machine="$UTENTE@" "$@" ||
        avviso "comando rimandato al prossimo riavvio: systemctl --user $*"
}
annota() { # annota FILE RIGA
    [ "$SIMULA" = 1 ] || grep -qxF -- "$2" "$R$STATO/$1" 2>/dev/null || printf '%s\n' "$2" >>"$R$STATO/$1"
}

# installa_file SORGENTE DESTINAZIONE [PROPRIETARIO]
# Se la destinazione esiste e non l'abbiamo creata noi, prima la salva.
installa_file() {
    local da=$1 a=$2 prop=${3:-root:root}
    if [ -e "$R$a" ] && cmp -s "$da" "$R$a"; then
        printf '   gia a posto: %s\n' "$a"
        return
    fi
    if [ -e "$R$a" ] && ! grep -qxF -- "$a" "$R$STATO/file" 2>/dev/null; then
        fai install -D -p -m 600 "$R$a" "$R$BACKUP$a"
        annota backup "$a"
    fi
    if [ -n "$R" ]; then
        fai install -D -m 644 "$da" "$R$a"
    else
        fai install -D -m 644 -o "${prop%:*}" -g "${prop#*:}" "$da" "$a"
    fi
    annota file "$a"
}
cartella_utente() { # crea ogni livello mancante con il proprietario giusto
    local d=$1
    [ -d "$R$d" ] && return
    cartella_utente "$(dirname "$d")"
    if [ -n "$R" ]; then fai mkdir "$R$d"; else fai install -d -o "$UTENTE" -g "$GRUPPO" "$d"; fi
}

# ---------------------------------------------------------------- controlli
passo "Controlli"
[ "$SIMULA" = 1 ] && echo "   PROVA: nessuna modifica verra' fatta"
if [ "$SIMULA" = 0 ] && [ -z "$R" ] && [ "$(id -u)" != 0 ]; then
    errore "serve sudo (oppure usa --dry-run)"
fi
id "$UTENTE" >/dev/null 2>&1 || errore "l'utente '$UTENTE' non esiste"
if [ "$UTENTE" = root ] && [ -z "$R" ]; then
    errore "indica l'utente del desktop con --utente NOME"
fi
[ "$QUI" != "$DEST" ] || errore "esegui install.sh dalla cartella del progetto scaricato, non da $DEST"
CASA=$(getent passwd "$UTENTE" | cut -d: -f6)
GRUPPO=$(id -gn "$UTENTE")
echo "   utente: $UTENTE ($CASA)"
if [ "$(dpkg --print-architecture 2>/dev/null)" != arm64 ]; then
    avviso "questo sistema non e' a 64 bit ARM: installazione pensata per Raspberry Pi OS 64-bit"
fi
# shellcheck source=/dev/null
[ "$( . /etc/os-release && echo "${VERSION_CODENAME:-}")" = trixie ] ||
    avviso "versione diversa da Debian 13 'trixie': non prevista"
if command -v python3 >/dev/null; then
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || errore "serve Python 3.11 o successivo"
fi

# ---------------------------------------------------------------- pacchetti
passo "Pacchetti"
PACCHETTI=(python3 curl logrotate)
[ "$KIOSK" = 1 ] && PACCHETTI+=(chromium fonts-dejavu-core fonts-dejavu-extra)
[ "$VNC" = 1 ] && PACCHETTI+=(tigervnc-standalone-server tigervnc-tools openbox xauth lxterminal alsa-utils)
[ "$JS8" = 1 ] && PACCHETTI+=(js8call)
MANCANTI=()
for p in "${PACCHETTI[@]}"; do
    [ "$(dpkg-query -W -f='${db:Status-Status}' "$p" 2>/dev/null)" = installed ] || MANCANTI+=("$p")
done
[ "$SIMULA" = 1 ] || mkdir -p "$R$STATO" "$R$BACKUP"
[ "$SIMULA" = 1 ] || chmod 700 "$R$BACKUP"
if [ ${#MANCANTI[@]} -gt 0 ]; then
    sistema apt-get update
    sistema apt-get install -y "${MANCANTI[@]}"
    [ -n "$R" ] || for p in "${MANCANTI[@]}"; do annota pacchetti "$p"; done
else
    echo "   tutti gia' presenti"
fi

# ---------------------------------------------------------------- programma
passo "Programma in $DEST"
fai rm -rf "$R$DEST"
fai mkdir -p "$R$DEST"
for f in stazione sistema docs config.example.toml README.md LICENSE install.sh uninstall.sh; do
    fai cp -r "$QUI/$f" "$R$DEST/$f"
done
[ -n "$R" ] || fai chown -R root:root "$DEST"
fai chmod -R u=rwX,go=rX "$R$DEST"
[ "$SIMULA" = 1 ] || find "$R$DEST" -name __pycache__ -prune -exec rm -rf {} +

passo "Configurazione locale"
if [ -e "$R/etc/stazione/config.toml" ]; then
    echo "   /etc/stazione/config.toml esiste gia': non la tocco"
else
    fai install -D -m 644 "$QUI/config.example.toml" "$R/etc/stazione/config.toml"
fi

# ---------------------------------------------------------------- servizi
passo "Servizio dashboard"
installa_file "$QUI/sistema/stazione-dashboard.service" /etc/systemd/system/stazione-dashboard.service
installa_file "$QUI/sistema/journald@stazione.conf" /etc/systemd/journald@stazione.conf
sistema systemctl daemon-reload
sistema systemctl enable stazione-dashboard.service
sistema systemctl restart stazione-dashboard.service

passo "Rotazione dei log di JS8Call"
TEMP=$(mktemp)
trap 'rm -f "$TEMP"' EXIT
sed -e "s|@CASA@|$CASA|g" -e "s|@UTENTE@|$UTENTE|g" -e "s|@GRUPPO@|$GRUPPO|g" \
    "$QUI/sistema/logrotate-js8call" >"$TEMP"
installa_file "$TEMP" /etc/logrotate.d/stazione-js8call

UNITA=$CASA/.config/systemd/user
if [ "$KIOSK" = 1 ]; then
    passo "Dashboard a tutto schermo all'avvio del desktop"
    cartella_utente "$UNITA"
    cartella_utente "$CASA/.config/autostart"
    installa_file "$QUI/sistema/stazione-kiosk.service" "$UNITA/stazione-kiosk.service" "$UTENTE:$GRUPPO"
    installa_file "$QUI/sistema/stazione-kiosk.desktop" "$CASA/.config/autostart/stazione-kiosk.desktop" "$UTENTE:$GRUPPO"
    # Spegnimento automatico dello schermo: salvo l'impostazione e lo disattivo.
    if [ -z "$R" ] && command -v raspi-config >/dev/null; then
        if [ ! -e "$STATO/blanking" ] && [ "$SIMULA" = 0 ]; then
            raspi-config nonint get_blanking >"$STATO/blanking" || rm -f "$STATO/blanking"
        fi
        # In raspi-config 1 = disattivato. Agisce sull'utente indicato da SUDO_USER.
        fai env SUDO_USER="$UTENTE" raspi-config nonint do_blanking 1 ||
            avviso "spegnimento schermo da disattivare a mano con raspi-config"
    fi
fi

if [ "$PUNTATORE" = 1 ]; then
    passo "Puntatore nascosto in labwc"
    if [ -n "$R" ]; then
        fai python3 "$QUI/sistema/puntatore.py" nascondi "$R$CASA/.config/labwc/rc.xml"
    else
        fai runuser -u "$UTENTE" -- python3 "$DEST/sistema/puntatore.py" nascondi "$CASA/.config/labwc/rc.xml" ||
            avviso "puntatore non modificato"
    fi
    annota puntatore "$CASA/.config/labwc/rc.xml"
fi

if [ "$VNC" = 1 ]; then
    passo "Desktop virtuale per JS8Call (VNC solo da localhost)"
    cartella_utente "$UNITA"
    cartella_utente "$CASA/.config/stazione"
    installa_file "$QUI/sistema/stazione-radio.service" "$UNITA/stazione-radio.service" "$UTENTE:$GRUPPO"
    if [ -z "$R" ] && [ ! -e "/var/lib/systemd/linger/$UTENTE" ]; then
        annota linger "$UTENTE"
        fai loginctl enable-linger "$UTENTE"
    fi
fi
utente_systemctl daemon-reload
if [ "$VNC" = 1 ]; then
    utente_systemctl enable stazione-radio.service
    [ -s "$R$CASA/.config/stazione/vncpasswd" ] && utente_systemctl start stazione-radio.service
fi

# ---------------------------------------------------------------- fine
passo "Fatto"
[ "$SIMULA" = 1 ] && { echo "   Era una prova: nulla e' stato modificato."; exit 0; }
echo "   Dashboard:       http://$(hostname).local:8080/  (dalla rete di casa)"
echo "   Configurazione:  /etc/stazione/config.toml"
echo "   Log:             journalctl --namespace=stazione -u stazione-dashboard"
if [ "$VNC" = 1 ] && [ ! -s "$R$CASA/.config/stazione/vncpasswd" ]; then
    echo "   DA FARE come utente $UTENTE (senza sudo), per scegliere la password VNC:"
    if command -v tigervncpasswd >/dev/null; then
        echo "       tigervncpasswd ~/.config/stazione/vncpasswd && systemctl --user restart stazione-radio"
    else
        # Su alcune distribuzioni il comando si chiama solo vncpasswd, su altre quello e' di RealVNC.
        avviso "tigervncpasswd non trovato: serve lo strumento password di TigerVNC (vedi la guida)"
    fi
fi
[ "$KIOSK" = 1 ] && echo "   Il tutto schermo parte al prossimo riavvio: sudo reboot"
exit 0
