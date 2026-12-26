# Display LCD 3,5" GPIO/SPI: prova separata

> **Stato: provato su un solo esemplare**, il 26 dicembre 2026 (Raspberry Pi 4, Raspberry Pi OS
> Trixie, display GPIO/SPI 480×320). I cloni sono molti e diversi: sul tuo i parametri possono
> cambiare. `install.sh` non configura il display.

Configurazione che ha funzionato in modo permanente su quell'esemplare:

    dtparam=spi=on
    dtoverlay=piscreen,drm,speed=16000000,rotate=0

Lì `rotate=0` era l'orientamento giusto, mentre 90 e 270 davano l'immagine laterale.

**Non usare `goodtft/LCD-show`:** quegli script sostituiscono file di sistema senza un annullamento
affidabile e sono nati per versioni vecchie di Raspberry Pi OS.

## Prima di iniziare

- La dashboard deve già funzionare dal browser e SSH deve essere raggiungibile: così, anche a
  schermo spento, il Raspberry resta gestibile.
- Fotografa il retro del display (sigla, revisione) e annota il venditore. Ipotesi di partenza:
  controller **ILI9486**, touch XPT2046, come i cloni Waveshare 3.5" (A). Se la sigla dice altro
  (ILI9488, ST7796, "MHS"), fermati: servono parametri diversi.
- Monta o smonta il display **solo a Raspberry spento e scollegato**, controllando l'allineamento
  del connettore: uno sfasamento di un pin può danneggiare entrambi.

## 1. Backup

    sudo cp -a /boot/firmware/config.txt /boot/firmware/config.txt.prima-del-lcd

## 2. Prova per un solo avvio

Il Pi 4 può avviarsi **una sola volta** con un file alternativo, `tryboot.txt`. Al riavvio
successivo, o togliendo corrente, torna da solo al `config.txt` normale.

    sudo cp /boot/firmware/config.txt /boot/firmware/tryboot.txt
    sudo nano /boot/firmware/tryboot.txt

Aggiungi in fondo:

    [all]
    dtparam=spi=on
    dtoverlay=piscreen,drm,speed=16000000,rotate=0

`piscreen` è incluso in Raspberry Pi OS; `drm` sceglie il driver grafico moderno; 16 MHz è una
velocità prudente. Poi:

    sudo reboot "0 tryboot"

## 3. Cosa osservare

Via SSH:

    dmesg | grep -iE 'ili9486|spi'
    ls /sys/class/drm

| Cosa vedi | Significato e passo successivo |
|---|---|
| Testo o desktop sul display | Driver giusto: vai al punto 4 |
| Immagine capovolta o laterale | Cambia `rotate` (0, 90, 180, 270) e riprova |
| Schermo bianco, nessun errore | Controller o piedini diversi: **fermati** e annulla (punto 5) |
| Disturbi o colori sporchi | Riduci `speed` a 12000000 |
| Testo in console, ma niente desktop | Limite del desktop Wayland: vedi sotto |

Sull'esemplare provato il desktop predefinito (labwc) funziona. Se sul tuo si vede solo la console,
puoi passare a X11: `sudo raspi-config` > Advanced Options > Wayland > X11. Si annulla dallo stesso
menu. L'avvio della dashboard è scritto per entrambi.

La dashboard non richiede il touch. Sull'esemplare provato il sistema lo riconosceva come
`ADS7846 Touchscreen`, associato a `SPI-1`.

## 4. Rendere definitivo (solo dopo una prova riuscita)

    sudo cp /boot/firmware/tryboot.txt /boot/firmware/config.txt
    sudo reboot

## 5. Annullare

    sudo cp /boot/firmware/config.txt.prima-del-lcd /boot/firmware/config.txt
    sudo reboot

Se il Raspberry non si avvia: spegni, metti la SD nel PC, apri la partizione `bootfs` e copia
`config.txt.prima-del-lcd` sopra `config.txt`.

## 6. Nascondere il puntatore (facoltativo)

In labwc si aggiungono due voci a `~/.config/labwc/rc.xml`:

    <mouse><hideCursor>yes</hideCursor><hideCursorDelay>1000</hideCursorDelay></mouse>

Quel file può già contenere l'associazione del touch, quindi non va sovrascritto. Lo fa per te:

    sudo ./install.sh --nascondi-puntatore      # aggiungi le altre opzioni che usi

Salva prima una copia accanto al file, aggiunge solo quelle voci e lascia il resto com'è.
`uninstall.sh` toglie soltanto ciò che ha aggiunto. Ha effetto al prossimo accesso al desktop.
Le due voci sono state provate a mano sul Raspberry; l'aggiunta automatica solo nei test.

## Verifica finale

- [ ] dashboard a tutto schermo, senza bordi né tagli, leggibile a distanza
- [ ] TX simulata ben visibile (vedi la guida di installazione)
- [ ] dashboard ripartita da sola dopo un riavvio
