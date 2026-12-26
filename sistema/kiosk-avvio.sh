#!/bin/sh
# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later
# Eseguito dal desktop (Wayland o X11) all'accesso: passa a systemd le variabili
# della sessione grafica e avvia il kiosk, che systemd riavvia in caso di errore.
# Il desktop virtuale della radio (stazione-radio) non passa mai di qui.
for v in DISPLAY WAYLAND_DISPLAY XAUTHORITY XDG_SESSION_TYPE; do
    if printenv "$v" >/dev/null; then
        systemctl --user import-environment "$v"
    else
        systemctl --user unset-environment "$v"
    fi
done
exec systemctl --user restart stazione-kiosk.service
