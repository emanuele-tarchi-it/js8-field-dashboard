#!/bin/sh
# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later
# Desktop virtuale :5 (VNC sulla porta 5905, SOLO da localhost: ci si entra via SSH).
# Non avvia programmi radio: JS8Call lo apri tu dal menu (tasto destro).
set -eu
schermo=:5
password="$HOME/.config/stazione/vncpasswd"
if [ ! -s "$password" ]; then
    # Non "vncpasswd": su Raspberry Pi OS puo' essere quello di RealVNC, che non crea questo file.
    echo "Password VNC mancante. Creala con: tigervncpasswd $password" >&2
    exit 1
fi

runtime="${XDG_RUNTIME_DIR:?}/stazione-radio"
mkdir -p "$runtime"
chmod 700 "$runtime"
export XAUTHORITY="$runtime/Xauthority"
rm -f "$XAUTHORITY"
touch "$XAUTHORITY"
xauth -q add "$schermo" . "$(mcookie)"

Xtigervnc "$schermo" -localhost=1 -rfbport 5905 -SecurityTypes VncAuth -PasswordFile "$password" \
    -auth "$XAUTHORITY" -geometry 1280x800 -depth 24 -AlwaysShared=1 -desktop "Radio" &
xvnc=$!
trap 'kill "$xvnc" 2>/dev/null || true' EXIT INT TERM

export DISPLAY="$schermo"
unset WAYLAND_DISPLAY
i=0
until xauth -q list "$schermo" >/dev/null && [ -S "/tmp/.X11-unix/X${schermo#:}" ]; do
    i=$((i + 1))
    [ "$i" -lt 50 ] || exit 1
    sleep 0.2
done
openbox --config-file /opt/stazione/sistema/openbox.xml &
# Se lo schermo virtuale cade, lo script termina e systemd lo ricrea.
wait "$xvnc"
