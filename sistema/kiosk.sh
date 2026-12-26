#!/bin/sh
# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later
# Apre Chromium a tutto schermo sulla dashboard, quando il backend risponde.
set -eu
porta=$(cd /opt/stazione && python3 -c 'from stazione import config; print(config.carica()["web"]["porta"])')
url="http://127.0.0.1:$porta/"
until curl -fsS -o /dev/null --max-time 2 "$url"; do sleep 2; done

# Profilo in RAM: nessuna scrittura su microSD e nessun avviso dopo uno spegnimento brusco.
profilo="${XDG_RUNTIME_DIR:?}/stazione-kiosk"
rm -rf "$profilo"
browser=$(command -v chromium || command -v chromium-browser)
exec "$browser" --kiosk --user-data-dir="$profilo" --disk-cache-size=1048576 \
    --no-first-run --noerrdialogs --disable-infobars --disable-session-crashed-bubble \
    --password-store=basic --disable-sync --disable-background-networking --disable-component-update \
    --disable-features=Translate --window-position=0,0 --window-size=480,320 \
    --ozone-platform-hint=auto --force-device-scale-factor=1 "$url"
