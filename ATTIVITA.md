# Registro delle attività — Modbus-Maps

Registro delle attività svolte dagli agenti (Claude Code, Codex) in questo
progetto. Regole in `PlatformIO/AGENTS.md`, sezione «Registro delle attività
per progetto». Voci più recenti in alto, in forma estesa; nessun segreto.

## Voci

### 2026-12-17 — Ricerca dei mapping mancanti e integrazione nel vocabolario

Ricercate le tabelle dei registri nelle fonti pubbliche e confrontate con i
decoder di `14deacd`. Aggiunti 82 campi alle mappe esistenti, aggiornato il
check Setecna e introdotto il profilo Huawei SUN2000 V3.0 di sola lettura con
138 campi. Estesi i vocabolari italiano e inglese di 30 voci ciascuno.
Verificati 33 test, validazione di 163 sorgenti e invariabilità delle letture
e scritture preesistenti. I riferimenti e i casi non risolti sono nel §19 di
REPORT.md. Nessun collaudo fisico, aggiornamento dei consumatori o pubblicazione.

### 2026-12-17 — Correzioni dopo l’audit e controlli permanenti

Su richiesta dell’utente, riesaminate le anomalie del rapporto al commit `a82985c`.
Separati i profili Fronius, corretti periodo Seneca, limiti Kostal, funzioni FC04,
scale, unità e collegamenti. Escluse le interpretazioni ambigue TEM e ZCS mantenendo
le letture grezze. Aggiunti 31 check e i controlli comuni documentati nel README.
Verificati 31 test, 162 sorgenti e la riproducibilità del v1 originale con il nuovo
generatore sui dati precedenti. Risultati e limiti nel §18 di REPORT.md.
Nessuna prova su apparati, modifica dei consumatori, pubblicazione o push.
Restano da confermare sul campo profili, scale dedotte e compatibilità dei firmware.

### 2026-12-17 — Audit di coerenza delle mappe

Esaminati i 130 sorgenti alla revisione `c369c8c`, i vocabolari e i due pacchetti locali. I 23 test e la validazione sono passati. I cataloghi rigenerati in memoria coincidono con quelli locali. Il rapporto `AUDIT-2026-12-17.md` elenca le differenze fra telemetria e verifiche rapide, le sovrapposizioni e i limiti delle scritture. Restano prioritari il profilo Fronius DM e la conversione del periodo Seneca S604. Nessuna modifica alle mappe, nessuna prova su dispositivi o nuova consultazione dei manuali, nessuna pubblicazione.

### 2026-12-16 — Creazione del registro

Registro creato in applicazione della regola generale «Registro delle attività
per progetto» richiesta dall’utente per tutti i progetti sotto PlatformIO.
Nessuna attività precedente riportata: lo storico anteriore è nella cronologia
git e negli AGENTS.md.
