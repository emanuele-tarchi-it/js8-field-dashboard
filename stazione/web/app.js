// SPDX-FileCopyrightText: 2026 Emanuele Tarchi
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Sola lettura: chiede /api/stato una volta al secondo e lo disegna.
// I testi arrivano via radio, quindi si usa solo textContent, mai HTML.

const el = (id) => document.getElementById(id);
const schermo = el("schermo");
const TIPI = { DIRETTO: "A ME", HEARTBEAT: "HB", GENERALE: "GEN" };
const SCADENZA_MS = 4000;
let ultimaRisposta = null; // { utc, scarto, quando }
let precedente = "";

function scrivi(id, testo) {
  const nodo = typeof id === "string" ? el(id) : id;
  if (nodo.textContent !== testo) nodo.textContent = testo; // meno ridisegni sull'LCD SPI
}

const oraDi = (iso, lunghezza = 5) => (iso ? iso.slice(11, 11 + lunghezza) : "--:--");

function eta(s) {
  if (s < 60) return `${s} s fa`;
  if (s < 3600) return `${Math.floor(s / 60)} min fa`;
  return `${Math.floor(s / 3600)} h fa`;
}

function mhz(hz) {
  return (hz / 1e6).toLocaleString("it-IT", { minimumFractionDigits: 3, maximumFractionDigits: 4 }) + " MHz";
}

function spia(id, testo, classe) {
  scrivi(el(id).querySelector("i"), testo);
  el(id).className = "spia " + classe;
}

function riga(a) {
  const li = document.createElement("li");
  li.className = a.categoria + (a.storico ? " storico" : "");
  const celle = [
    ["st", a.storico ? "ST" : ""],
    ["ora", oraDi(a.utc)],
    ["tipo", TIPI[a.categoria]],
    ["chi", a.nominativo || "?"],
    ["testo", a.testo + (a.completo ? "" : " …")],
    ["loc", (a.locatore || "").slice(0, 4)],
    ["snr", a.snr === null ? "" : (a.snr > 0 ? "+" : "") + a.snr],
  ];
  for (const [classe, testo] of celle) {
    const cella = document.createElement("span");
    cella.className = classe;
    cella.textContent = testo;
    li.append(cella);
  }
  return li;
}

function disegnaAscolti(ascolti) {
  const chiave = JSON.stringify(ascolti);
  if (chiave === precedente) return;
  precedente = chiave;
  if (ascolti.length) {
    el("ascolti").replaceChildren(...ascolti.map(riga));
  } else {
    const vuoto = document.createElement("li");
    vuoto.className = "vuoto";
    vuoto.textContent = "Nessun ascolto ricevuto";
    el("ascolti").replaceChildren(vuoto);
  }
}

function disegna(d) {
  schermo.dataset.stato = d.stato.codice;
  schermo.dataset.origine = d.dati.origine;
  document.title = `${d.nominativo} · ${d.stato.codice}`;
  scrivi("nominativo", d.nominativo);
  scrivi("stato", d.stato.codice);
  scrivi("modo", d.modo);

  const f = d.frequenza;
  scrivi("banda", f ? f.banda || "fuori banda" : "—");
  scrivi("frequenza", f ? mhz(f.dial_hz) : "—");
  scrivi("frequenza-nota", !f ? (d.programma.attivo ? "non ancora comunicata" : "frequenza assente") : f.attuale ? "" : `storica, ${oraDi(f.utc)} UTC`);

  const storici = d.ascolti.some((a) => a.storico);
  scrivi("motivo", d.stato.motivo + (storici ? "  ·  ST = storico" : ""));
  disegnaAscolti(d.ascolti);

  const ntp = d.sistema.ntp || "SCONOSCIUTO";
  scrivi("sincronia", { SINCRONIZZATA: "sincronizzata", "NON SINCRONIZZATA": "NON sincronizzata" }[ntp]
    || "sincron. ignota");
  el("ntp").className = ntp === "SINCRONIZZATA" ? "" : "avviso";

  const { qdx, ethernet } = d.sistema;
  spia("qdx", qdx === "COLLEGATO" ? "OK" : qdx === "ASSENTE" ? "ASSENTE" : "?", qdx === "COLLEGATO" ? "ok" : qdx === "ASSENTE" ? "male" : "");
  spia("ethernet", ethernet === "COLLEGATA" ? "OK" : ethernet === "SCOLLEGATA" ? "GIÙ" : ethernet === "ASSENTE" ? "ASSENTE" : "?",
    ethernet === "COLLEGATA" ? "ok" : ethernet === "SCOLLEGATA" || ethernet === "ASSENTE" ? "male" : "");
  const sim = d.dati.origine === "SIMULATO";
  spia("programma", d.programma.attivo ? (sim ? "SIMULATO" : "ATTIVO") : "NON ATTIVO", d.programma.attivo && !sim ? "ok" : "");

  const { origine, fonte, ultimo_utc: ultimo, eta_s: secondi } = d.dati;
  scrivi("dati", origine === "ASSENTE" ? "DATI ASSENTI: mai ricevuto nulla da JS8Call"
    : `DATI ${sim ? "SIMULATI, NON DALLA RADIO" : "REALI da " + fonte}  ·  ultimo ${oraDi(ultimo, 8)}, ${eta(secondi)}`);
}

// Il servizio non risponde: niente di cio' che e' a schermo puo' passare per attuale.
function disegnaIrraggiungibile() {
  schermo.dataset.stato = "ERRORE";
  scrivi("stato", "ERRORE");
  scrivi("motivo", "Servizio dashboard non raggiungibile: dati fermi");
  scrivi("orologio", "--:--:--");
  scrivi("utc", "--:--:--");
  scrivi("sincronia", "non disponibile");
  el("ntp").className = "avviso";
  scrivi("modo", "?");
  scrivi("frequenza-nota", "non aggiornata");
  for (const id of ["qdx", "ethernet", "programma"]) spia(id, "?", "");
  schermo.dataset.origine = "ASSENTE";
  scrivi("dati", "DATI ASSENTI: nessuna risposta dal servizio");
  for (const li of el("ascolti").children) {
    if (!li.classList.contains("vuoto")) li.classList.add("storico");
  }
  precedente = "";
}

async function chiedi() {
  try {
    const r = await fetch("/api/stato", { signal: AbortSignal.timeout(3000) });
    if (!r.ok) throw new Error(r.status);
    const d = await r.json();
    ultimaRisposta = { utc: Date.parse(d.utc), scarto: d.scarto_locale_s * 1000, quando: performance.now() };
    disegna(d);
  } catch {
    if (!ultimaRisposta || performance.now() - ultimaRisposta.quando > SCADENZA_MS) {
      ultimaRisposta = null;
      disegnaIrraggiungibile();
    }
  }
  setTimeout(chiedi, 1000);
}

// Tra una risposta e l'altra l'orologio prosegue dall'ora del Raspberry, non del PC che guarda.
// In grande l'ora locale secondo il fuso del Raspberry, in piccolo l'UTC.
setInterval(() => {
  if (!ultimaRisposta) return;
  const utc = ultimaRisposta.utc + performance.now() - ultimaRisposta.quando;
  const ora = (ms) => new Date(ms).toISOString().slice(11, 19);
  scrivi("orologio", ora(utc + ultimaRisposta.scarto));
  scrivi("utc", ora(utc));
}, 250);

function adatta() {
  const scala = Math.min(innerWidth / 480, innerHeight / 320);
  schermo.style.transform = scala === 1 ? "none" :
    `translate(${(innerWidth - 480 * scala) / 2}px, ${(innerHeight - 320 * scala) / 2}px) scale(${scala})`;
}
addEventListener("resize", adatta);
adatta();
chiedi();
