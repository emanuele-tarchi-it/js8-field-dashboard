# JS8 Field Dashboard

[![Test](https://github.com/emanuele-tarchi-it/js8-field-dashboard/actions/workflows/test.yml/badge.svg)](https://github.com/emanuele-tarchi-it/js8-field-dashboard/actions/workflows/test.yml)

Read-only JS8Call dashboard for Raspberry Pi field and remote stations.
Dashboard JS8Call in sola lettura per stazioni radioamatoriali su Raspberry Pi.

![Ricezione, dati simulati](docs/immagini/rx-simulato.png)

*All pictures show simulated data. Le immagini mostrano dati simulati.*

## In English

A full-screen station summary for a 480×320 LCD, also viewable from any browser on your home
network: status (idle / RX / **TX** / error), band and dial frequency, local time and UTC, clock
sync, the last 5 JS8 messages (directed to you, heartbeat, general), radio USB and Ethernet status.
It always tells real, simulated, stale and missing data apart.

**It is strictly read-only.** It listens to the UDP messages that JS8Call sends out. It never
transmits, never drives PTT/CAT, never changes frequency or mode, and never opens the radio's
serial port.

**Try it without a radio** (Python 3.11+, no extra packages), then open <http://localhost:8080>:

    git clone https://github.com/emanuele-tarchi-it/js8-field-dashboard.git
    cd js8-field-dashboard
    python3 -m stazione --demo

**Install on a Raspberry Pi 4** (Raspberry Pi OS 64-bit "Trixie", with desktop):

    ./install.sh --dry-run --con-js8call     # shows every step, changes nothing
    sudo ./install.sh --con-js8call          # --con-js8call also installs JS8Call
    sudo nano /etc/stazione/config.toml      # set your callsign ("nominativo")
    sudo systemctl restart stazione-dashboard

In JS8Call, *Settings > Reporting > API*: enable the **UDP Server API** towards `127.0.0.1` port
`2242`; leave **Accept UDP Requests** and the TCP API **off**.

**Security:** the web page has **no authentication**. Keep it on a trusted home network and never
forward its port on your router. VNC listens on localhost only: reach it through an SSH tunnel.

**Status:** tested on a real Raspberry Pi 4 with a 480×320 SPI LCD and a real JS8Call, *without a
radio attached*. The QRP Labs QDX, its CAT and audio, real RF reception and transmission are
**not tested yet**. The interface and the detailed guides are in Italian.

**Roadmap (not implemented):** a local *field mode*, where the operator uses the touch screen and a
physical keyboard to answer stations, call CQ and choose the band, with JS8Call as the radio and
decoding engine and a STOP control always within reach. Today's software is read-only and cannot
transmit. The LAN page will stay read-only.

---

## Caratteristiche

- Pensata per LCD 480×320, leggibile a distanza; la stessa pagina si apre dal browser di casa.
- Stato IN ATTESA / RX / **TX** / ERRORE, con il motivo scritto sotto.
- Banda e frequenza, modo, ora locale in grande e UTC in piccolo con stato di sincronizzazione.
- Ultimi 5 ascolti, con ora UTC, nominativo, testo, locatore e SNR quando disponibili.
- Dati reali, simulati, storici e assenti sempre distinti.
- Solo libreria standard di Python e HTML/CSS/JS: nessuna dipendenza da scaricare.
- Installer ripetibile con `--dry-run`, copie di sicurezza e disinstallazione.
- Desktop virtuale separato per usare JS8Call dal PC, senza occupare l'LCD.

## Architettura

    JS8Call ──UDP 127.0.0.1:2242──> backend Python ──HTTP, solo lettura──> LCD e browser LAN

È JS8Call a spedire i dati; la dashboard ascolta e non risponde mai. JS8 è la priorità: un altro
programma (es. WSJT-X/FT8) potrà diventare una nuova fonte, ma oggi non è implementato.
Dettagli in [ARCHITETTURA.md](docs/ARCHITETTURA.md).

## Demo

Dalla cartella del progetto, con Python 3.11 o successivo:

    python3 -m stazione --demo                    # ciclo completo
    python3 -m stazione --demo --scenario tx      # rx, tx, ptt-bloccato, chiuso, muto

Poi apri <http://localhost:8080>. I dati sono finti e la riga in basso lo dice sempre. Senza
`--demo` i dati simulati vengono **ignorati**, a meno di impostare `accetta = true` nella
sezione `[simulazione]` della configurazione locale.

## Installazione rapida

Su Raspberry Pi OS 64-bit con desktop:

    git clone https://github.com/emanuele-tarchi-it/js8-field-dashboard.git
    cd js8-field-dashboard
    ./install.sh --dry-run --con-js8call
    sudo ./install.sh --con-js8call

Poi metti il tuo nominativo in `/etc/stazione/config.toml` e segui la guida:

- [Installazione passo per passo e impostazioni di JS8Call](docs/INSTALLAZIONE.md)
- [Display LCD GPIO/SPI](docs/LCD.md)

## Sicurezza e privacy

- **Nessun comando alla radio:** il codice non trasmette, non comanda PTT/CAT, non cambia
  frequenza o modo. Il servizio systemd non vede `/dev`, quindi non può aprire la seriale.
- **La pagina web non ha autenticazione.** Chiunque sia nella tua rete può leggerla. Tienila su una
  rete domestica fidata e **non** creare port forwarding sul router. Le richieste che non arrivano
  da reti private vengono rifiutate, ma non è un sostituto di una password.
- **VNC resta su localhost** e si raggiunge solo dentro un tunnel SSH.
- **I tuoi dati restano locali:** nominativo, locatore e password stanno in file esclusi da Git.
- **JS8Call, di suo, può pubblicare** nominativo, locatore e ascolti su Internet. La guida spiega
  come tenere spento questo invio.

## Stato del progetto

| Provato su hardware reale (26 dicembre 2026) | Non ancora provato |
|---|---|
| Installazione su Raspberry Pi 4, Raspberry Pi OS Trixie | QDX collegato via USB |
| LCD 480×320 con dashboard a tutto schermo | CAT e audio del QDX |
| Dashboard dal browser di un PC in LAN | Antenna, ricezione e decodifica di segnali veri |
| Desktop virtuale TigerVNC in tunnel SSH | Trasmissione RF |
| JS8Call reale, senza radio, che alimenta la dashboard | Installazione definitiva con Ethernet |
| Simulatore RX/TX sull'LCD | |
| Servizi di nuovo attivi dopo un riavvio | |

Non ci sono ancora release.

### Cosa significano gli stati

| Stato | Significato |
|---|---|
| IN ATTESA | JS8Call è chiuso o non manda dati |
| RX | JS8Call è attivo e non trasmette. **Non** garantisce che l'audio della radio arrivi |
| TX | JS8Call ha dichiarato il PTT attivo. Non misura la potenza in antenna |
| ERRORE | QDX assente, API muta, PTT attivo da oltre 90 s, contatto perso in TX o porta occupata |

Negli ascolti: **A ME** = diretto al tuo nominativo, **HB** = heartbeat, **GEN** = attività
generale, **ST** = storico, **…** = messaggio ancora incompleto.

## Roadmap

La dashboard di oggi **non può trasmettere né comandare la radio**. L'obiettivo a lungo termine è una
vera stazione da campo, usabile seduti in un prato o su una cima.

| Fase | Contenuto | Stato |
|---|---|---|
| 1. Modalità remota | Stazione fissa (es. in garage): JS8Call sul Raspberry, controllo dal PC di casa via VNC in SSH, dashboard LCD/LAN in sola lettura | **Disponibile.** Provata senza radio; con QDX e RF ancora da provare |
| 2. Modalità campo locale | Dashboard touch interattiva e tastiera fisica USB/Bluetooth, con JS8Call come motore radio e di decodifica | **Non implementata** |
| 3. Pagina LAN | Resta in sola lettura, finché non esisterà un progetto separato e sicuro per autenticazione e controllo remoto | **Regola già in vigore** |
| 4. Sensori da campo | GPS per ora e locatore, stato della batteria, informazioni su antenna e SWR quando disponibili | **Non implementata** |

Nella modalità campo l'operatore dovrà poter:

- toccare una stazione o un messaggio ricevuto e rispondere;
- scrivere con una tastiera fisica;
- chiamare CQ e inviare heartbeat, risposta SNR, INFO e macro;
- scegliere banda e frequenza;
- vedere la coda dei messaggi e lo stato TX/RX, con **STOP sempre raggiungibile**;
- attivare esplicitamente il trasmettitore, con conferme contro i tocchi accidentali.

Vincoli e punti aperti sono in [ARCHITETTURA.md](docs/ARCHITETTURA.md#roadmap-modalità-campo-non-implementata).

## Test

    python3 -m unittest

## Licenza e copyright

Copyright © 2026 **Emanuele Tarchi**, ideatore e autore del progetto.

Software libero, distribuito con licenza **GNU GPL versione 3 o successiva**
(`GPL-3.0-or-later`): vedi [LICENSE](LICENSE). È fornito senza alcuna garanzia. L'uso della
stazione, comprese licenza e trasmissioni, resta responsabilità di chi la opera.

JS8Call, QRP Labs e gli altri nomi citati appartengono ai rispettivi titolari; questo progetto è
indipendente.
