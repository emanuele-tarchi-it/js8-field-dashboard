# Architettura di JS8 Field Dashboard

    JS8Call ──UDP 127.0.0.1:2242──> fonti/js8call.py ─eventi─> stato.py ──> server.py ──> pagina web
    (o simulatore)                                    sistema.py ──┘        (solo GET)     LCD e browser

- `fonti/`: traduce il protocollo di un programma negli eventi comuni di `eventi.py`.
- `stato.py`: decide stato generale, unione dei pezzi dello stesso messaggio, categorie, scadenze.
- `sistema.py`: legge da `/sys` e `/proc` presenza del QDX, Ethernet e processo JS8Call; chiede
  al kernel se l'ora è sincronizzata.
- L'ora locale è l'UTC più lo scarto del fuso del sistema, calcolato dal backend: chi guarda da un
  altro fuso vede l'ora della stazione.
- `simulatore.py`: dati finti, marcati in ogni messaggio e ignorati se non richiesti.
- `server.py`: serve la pagina e `/api/stato`, solo alle reti private configurate.
- `web/`: chiede lo stato una volta al secondo.

## Perché UDP e non TCP

Con l'UDP è JS8Call a spedire: la dashboard riceve senza inviare nulla, e in JS8Call può restare
spento "Accept UDP Requests". Con il TCP, invece, la frequenza andrebbe richiesta con un comando,
quindi bisognerebbe permettere a JS8Call di accettare comandi, trasmissione compresa. Inoltre via
TCP `STATION.STATUS` non arriva ai programmi in ascolto e il limite predefinito è una connessione.

## Garanzie di sola lettura

1. Il codice non contiene alcun invio verso JS8Call (lo controlla un test).
2. Il servizio systemd usa `PrivateDevices`: dentro il servizio `/dev/ttyACM*` e le schede audio
   non esistono.
3. JS8Call ignora comunque le richieste, se segui le impostazioni della guida.

## Aggiungere un programma (es. WSJT-X), in futuro

1. Crea `fonti/wsjtx.py`: un thread che ascolta i suoi messaggi UDP e consegna
   `Pacchetto("WSJT-X", "FT8", simulato, eventi)` allo stato.
2. Aggiungi una riga in `fonti/__init__.py` e una sezione in `config.example.toml`.

La pagina prende modo e nome dai dati. Restano da decidere allora: precedenza fra due programmi
aperti insieme, scadenza di contatto propria e nome del processo in `sistema.py`.

## Limiti noti

- Se la dashboard riparte mentre JS8Call è già aperto, la frequenza resta "non ancora comunicata"
  finché JS8Call non decodifica qualcosa, trasmette o cambia banda. Se riparte durante una TX,
  mostra RX fino alla trasmissione successiva.
- Senza CAT funzionante, la frequenza è quella impostata in JS8Call, non quella della radio.
- Gli ascolti sono solo in memoria: un riavvio del servizio li azzera.
- L'API non dice se JS8Call sta davvero ricevendo audio.
