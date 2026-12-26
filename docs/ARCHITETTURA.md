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

## Roadmap: modalità campo (non implementata)

Nulla di questa sezione esiste nel codice. Serve a non prendere oggi scelte che la ostacolino.

**Obiettivo:** operare sul posto con schermo touch e tastiera fisica: rispondere a una stazione, CQ,
heartbeat, SNR, INFO, macro, scelta di banda e frequenza, coda dei messaggi, STOP. JS8Call resta il
motore radio e di decodifica; la dashboard ne diventa il pannello locale.

    oggi:    JS8Call ──eventi──> dashboard in sola lettura ──> LCD e LAN
    futuro:  JS8Call ──eventi──> dashboard in sola lettura ──> LAN   (invariata)
             JS8Call <──comandi── componente locale separato <── touch e tastiera sul posto

**Regole di progetto**

1. I comandi staranno in un componente separato e spento per impostazione predefinita. Il servizio
   attuale non riceverà funzioni di trasmissione: le garanzie qui sopra restano valide.
2. I comandi si accetteranno solo dallo schermo e dalla tastiera della stazione, mai dalla LAN. Il
   controllo remoto dalla pagina web richiederebbe un progetto a parte, con autenticazione.
3. Trasmettitore spento all'avvio, attivazione esplicita, conferme contro i tocchi accidentali.
4. STOP sempre visibile, senza conferma, e funzionante anche se il resto della pagina è bloccato.
5. Prima il simulatore, poi un carico fittizio, infine l'antenna.

**Punti da risolvere prima di scriverla**

- **STOP e versione di JS8Call.** Dalla lettura dei sorgenti, l'API della 2.2.0, quella nei
  repository, può inviare un messaggio e cambiare frequenza ma **non ha un comando per fermare la
  trasmissione**. Le versioni recenti hanno `RIG.TX_HALT`, la lettura della coda e l'invio di
  heartbeat. La modalità campo richiede quindi una versione più recente, da provare, oppure un altro
  modo sicuro di fermare la TX.
- **Permessi dell'API.** JS8Call dovrà accettare richieste, oggi tenute spente. L'API non ha
  autenticazione: qualunque programma sul Raspberry potrebbe allora trasmettere.
- **Schermo.** A 480×320 cinque righe da 26 px sono leggibili ma strette da toccare: servirà una
  disposizione propria. Il touch è stato riconosciuto su un esemplare, non provato con la dashboard.
- **Ora sul campo.** JS8 richiede l'ora precisa e senza rete non c'è NTP: il GPS può diventare
  necessario già per la modalità campo.
- **Sensori.** L'accordatore, la batteria e l'SWR si mostreranno solo se esiste una lettura reale,
  mai stimata.

## Limiti noti

- Se la dashboard riparte mentre JS8Call è già aperto, la frequenza resta "non ancora comunicata"
  finché JS8Call non decodifica qualcosa, trasmette o cambia banda. Se riparte durante una TX,
  mostra RX fino alla trasmissione successiva.
- Senza CAT funzionante, la frequenza è quella impostata in JS8Call, non quella della radio.
- Gli ascolti sono solo in memoria: un riavvio del servizio li azzera.
- L'API non dice se JS8Call sta davvero ricevendo audio.
