# Installazione passo per passo

Tempo: circa un'ora. LCD, radio e antenna **non servono** per arrivare in fondo.
Sostituisci `UTENTE` e `HOSTNAME` con l'utente e il nome del Raspberry che sceglierai.

> **Provato** il 26 dicembre 2026 su Raspberry Pi 4 con Raspberry Pi OS 64-bit (Debian Trixie),
> avviato da chiavetta USB: installazione, dashboard sull'LCD e in LAN, desktop virtuale via SSH,
> JS8Call reale senza radio, servizi attivi dopo un riavvio.
> **Non ancora provato:** QDX, CAT, audio, ricezione RF e trasmissione.

## 1. Scrivere la SD o la chiavetta USB

1. Sul PC apri **Raspberry Pi Imager** e scegli Raspberry Pi 4.
2. Sistema: **Raspberry Pi OS (64-bit)**, la versione *con desktop*, basata su Debian "Trixie".
   Non la Lite: la dashboard a tutto schermo usa il desktop.
3. Nelle personalizzazioni imposta:
   - nome del Raspberry a tua scelta;
   - utente e una password robusta;
   - fuso orario e tastiera;
   - **SSH attivo**. Con la password va bene; con la chiave pubblica è meglio.
   - Wi-Fi: lascialo vuoto, userai il cavo.
4. Scrivi il supporto e attendi la verifica.

## 2. Primo avvio via Ethernet

1. Inserisci la SD (o la chiavetta) e collega il cavo di rete. **Lascia scollegati LCD e radio.** Accendi.
2. Aspetta qualche minuto, poi dal PC:

       ssh UTENTE@HOSTNAME.local

   Se il nome non risponde, cerca l'indirizzo del Raspberry nella pagina del router.
3. Aggiorna:

       sudo apt update && sudo apt full-upgrade -y && sudo reboot

Sul router **non aprire alcuna porta**.

## 3. Scaricare e installare

Sul Raspberry, via SSH:

    sudo apt install -y git
    git clone https://github.com/emanuele-tarchi-it/js8-field-dashboard.git
    cd js8-field-dashboard
    ./install.sh --dry-run --con-js8call        # mostra tutto, non cambia nulla
    sudo ./install.sh --con-js8call

I nomi interni (`/opt/stazione`, `stazione-dashboard`…) sono volutamente generici.

Per aggiornare: `git pull` e di nuovo `install.sh` con le stesse opzioni. La configurazione locale
non viene toccata; i file preesistenti sostituiti finiscono in `/var/backups/stazione`.

**Metti il tuo nominativo** al posto di `N0CALL`:

    sudo nano /etc/stazione/config.toml
    sudo systemctl restart stazione-dashboard

**Scegli la password del desktop virtuale.** Senza sudo; contano solo i primi 8 caratteri; alla
domanda "view-only" rispondi `n`:

    tigervncpasswd ~/.config/stazione/vncpasswd
    ls -l ~/.config/stazione/vncpasswd          # il file deve esistere e non essere vuoto
    systemctl --user restart stazione-radio

> Usa **`tigervncpasswd`**, non `vncpasswd`: su Raspberry Pi OS `vncpasswd` può appartenere a
> RealVNC e non creare questo file. Su altre distribuzioni lo strumento di TigerVNC può chiamarsi
> solo `vncpasswd`: conta che il file sia stato creato.

Riavvia con `sudo reboot`, poi dal PC apri `http://HOSTNAME.local:8080/`.
Devi leggere **IN ATTESA** e **DATI ASSENTI**: è giusto così.

> La pagina **non ha autenticazione**: va tenuta sulla rete domestica fidata. Non esporla con il
> port forwarding del router.

L'ora grande segue il fuso del Raspberry (`timedatectl`; per cambiarlo:
`sudo timedatectl set-timezone Area/Città`, poi riavvia il servizio). Gli ascolti sono in UTC.

### Provare lo schermo con dati finti

I dati simulati sono **ignorati** per impostazione predefinita. Per vederli sull'LCD metti
`accetta = true` sotto `[simulazione]` in `/etc/stazione/config.toml`, riavvia il servizio e lancia
(Ctrl+C per fermare):

    cd /opt/stazione && python3 -m stazione.simulatore

Finita la prova rimetti `accetta = false` e riavvia il servizio.

## 4. Entrare nel desktop della radio

JS8Call vive in un desktop virtuale da 1280×800, separato dall'LCD. Accetta connessioni solo dal
Raspberry stesso, quindi ci si arriva dentro SSH, che cifra tutto. Sul PC:

    ssh -L 5905:127.0.0.1:5905 UTENTE@HOSTNAME.local

Lascia aperta quella finestra e collega un visualizzatore VNC (es. TigerVNC Viewer) a
`localhost:5905`. Clic sullo sfondo: menu con **JS8Call**, livelli audio e terminale.

Chiudere il visualizzatore non chiude JS8Call. Riavviare `stazione-radio` invece **sì**: non farlo
durante una trasmissione.

## 5. Configurare JS8Call per la prima prova

La versione nei repository è la 2.2.0; `--con-js8call` la installa. Per toglierla:
`sudo apt remove js8call`. Apri JS8Call dal menu del desktop virtuale, poi **File > Settings**.

Queste impostazioni servono a **non trasmettere e non pubblicare nulla** finché non lo decidi tu.

| Dove | Impostazione |
|---|---|
| General > Station | Il tuo nominativo e il tuo locatore, con la precisione che accetti di rendere nota |
| General > Behavior | **Transmitter (TX) off at startup**: acceso |
| General > Behavior | Trasmissione immediata di CQ / Reply / Info / Saved: spenta |
| General > Networking & Autoreply | **Turn autoreply on at startup**: spento |
| General > Networking & Autoreply | **Disable message relay (>) when autoreply is enabled**: acceso |
| Reporting > Network Services | **Enable spotting to reporting networks**: spento |
| Reporting > Network Services | **Enable spotting @APRSIS messages…**: spento |
| Reporting > API | **Enable UDP Server API**: acceso, verso `127.0.0.1` porta `2242` |
| Reporting > API | **Accept UDP Requests**: spento |
| Reporting > API | **Enable TCP Server API** e **Accept TCP Requests**: spenti |

> Lo spotting nasce **acceso**: JS8Call pubblica su Internet chi ascolti, con nominativo e locatore
> che hai inserito. Riaccendilo solo se lo vuoi.

Nella finestra principale, per iniziare: modalità **NORMAL+MULTI**, **RX** acceso, **TX**, **SPOT** e
**TUNE** spenti.

Premi OK e riavvia JS8Call. Entro pochi secondi la dashboard mostra **DATI REALI**. Senza QDX
leggerai "ERRORE: QDX non rilevato su USB": è il comportamento voluto.

### Senza radio collegata

- Con **Rig = None** imposta **PTT = VOX**. Con PTT = CAT, JS8Call segnala *Invalid PTT method*.
- Nella finestra **Rig Control Error**, **Cancel chiude JS8Call**; **OK** riporta alla configurazione.

## 6. Collegare il QDX: configurazione prevista, DA VERIFICARE

> Nulla di questa sezione è stato provato. Fai la prima prova **in sola ricezione, con TX spento**.

| Voce di JS8Call | Valore previsto |
|---|---|
| Rig | Kenwood TS-480 |
| Serial port | `/dev/ttyACM0` |
| Baud, bit di dati, bit di stop | 9600, 8, 1 |
| Handshake | None |
| PTT Method | CAT |
| Mode | None |
| Split Operation | None |
| Audio, ingresso e uscita | dispositivo USB del QDX, **Mono** |

1. Alimenta il QDX come previsto per la tua versione e collegalo via USB.
2. Controlla che si veda: `cat /sys/bus/usb/devices/*/product`. Se il nome non contiene "QDX",
   correggi `nome_usb_qdx` nella configurazione locale.
3. Prova **Test CAT**.

> **Attenzione: "Test PTT" trasmette davvero.** Non premerlo per curiosità: servono antenna adatta o
> carico fittizio, frequenza corretta e licenza.

Solo **un programma alla volta** può usare il QDX: chiudi JS8Call prima di aprirne un altro.

## 7. Se qualcosa non va

| Sintomo | Controllo |
|---|---|
| La pagina non si apre | `systemctl status stazione-dashboard` |
| Messaggi della dashboard | `journalctl --namespace=stazione -u stazione-dashboard` |
| "JS8Call aperto ma API muta" | punto 5, sezione API; poi riavvia JS8Call |
| "Porta UDP 2242 non disponibile" | un altro programma la usa: `sudo ss -lunp \| grep 2242` |
| VNC non risponde | `systemctl --user status stazione-radio` |
| Il simulatore non si vede | `accetta = true` in `[simulazione]`, poi riavvia il servizio |
| Tutto schermo assente | `systemctl --user status stazione-kiosk` |
| "UTC NON sincronizzata" | `timedatectl`; JS8 richiede l'ora giusta entro 1-2 secondi |

Per uscire dal tutto schermo: `systemctl --user stop stazione-kiosk`.

Log su microSD: la dashboard al massimo 16 MB; i file di testo di JS8Call vengono ruotati una
volta al giorno se superano 5 MB, con 3 copie compresse.

## 8. Disinstallare

    ./uninstall.sh --dry-run
    sudo ./uninstall.sh            # conserva configurazione, password VNC e pacchetti
    sudo ./uninstall.sh --tutto    # elimina anche configurazione, password, log e backup

I pacchetti aggiunti non vengono rimossi: lo script stampa il comando per farlo.

Per il display, vedi [Display LCD](LCD.md).
