# SPDX-FileCopyrightText: 2026 Emanuele Tarchi
# SPDX-License-Identifier: GPL-3.0-or-later

"""install.sh / uninstall.sh in una cartella finta: nessun effetto sul computer."""

import getpass
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
JOURNALD = "etc/systemd/journald@stazione.conf"


class Installazione(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.r = Path(temporanea.name)

    def esegui(self, script, *opzioni):
        e = subprocess.run([RADICE / script, "--utente", getpass.getuser(), *opzioni],
                           env={**os.environ, "STAZIONE_RADICE": str(self.r)}, capture_output=True, text=True)
        self.assertEqual(e.returncode, 0, e.stdout + e.stderr)
        return e.stdout

    def albero(self):
        return {str(p.relative_to(self.r)): p.read_bytes() for p in self.r.rglob("*") if p.is_file()}

    def test_dry_run_non_scrive_nulla(self):
        self.assertIn("nulla e' stato modificato", self.esegui("install.sh", "--dry-run", "--con-js8call"))
        self.assertEqual(self.albero(), {})
        self.esegui("install.sh")
        prima = self.albero()
        self.esegui("uninstall.sh", "--dry-run", "--tutto")
        self.assertEqual(self.albero(), prima)

    def test_ripetibile_backup_e_ripristino(self):
        originale = self.r / JOURNALD
        originale.parent.mkdir(parents=True)
        originale.write_text("# mio\n")
        self.esegui("install.sh")
        locale = self.r / "etc/stazione/config.toml"
        locale.write_text("[web]\nporta = 9000\n")
        self.esegui("install.sh")
        self.assertEqual(locale.read_text(), "[web]\nporta = 9000\n")
        self.assertEqual((self.r / "var/backups/stazione" / JOURNALD).read_text(), "# mio\n")
        self.assertIn("16M", originale.read_text())

        self.esegui("uninstall.sh")
        self.assertEqual(originale.read_text(), "# mio\n")
        self.assertTrue(locale.exists())
        self.assertFalse((self.r / "opt/stazione").exists())
        self.assertFalse((self.r / "etc/systemd/system/stazione-dashboard.service").exists())

    def test_disinstallazione_completa(self):
        self.esegui("install.sh")
        self.esegui("uninstall.sh", "--tutto")
        self.assertEqual(self.albero(), {})

    def test_puntatore_conserva_il_touch_e_si_annulla(self):
        rc = self.r / Path.home().relative_to("/") / ".config/labwc/rc.xml"
        rc.parent.mkdir(parents=True)
        for originale in ('<?xml version="1.0"?>\n<openbox_config xmlns="http://openbox.org/3.4/rc">\n'
                          '  <touch deviceName="ADS7846 Touchscreen" mapToOutput="SPI-1"/>\n</openbox_config>\n',
                          "<labwc_config><mouse><doubleClickTime>500</doubleClickTime></mouse></labwc_config>\n"):
            rc.write_text(originale)
            for _ in range(2):
                self.esegui("install.sh", "--nascondi-puntatore")
            nuovo = rc.read_text()
            self.assertEqual(nuovo.count("<hideCursor>yes</hideCursor>"), 1)
            self.assertEqual(nuovo.count("<mouse>"), 1)
            self.esegui("uninstall.sh")
            self.assertEqual(rc.read_text(), originale)

    def test_opzioni_senza(self):
        self.esegui("install.sh", "--senza-kiosk", "--senza-vnc")
        self.assertFalse([f for f in self.albero() if f.endswith(("kiosk.desktop", "radio.service"))
                          and not f.startswith("opt/")])
