# Registro delle attività — Modbus-Maps

Registro delle attività svolte dagli agenti (Claude Code, Codex) in questo
progetto. Regole in `PlatformIO/AGENTS.md`, sezione «Registro delle attività
per progetto». Voci più recenti in alto, in forma estesa; nessun segreto.

## Voci

### 2026-12-17 — Preparazione del push e avvio della fase 2

L’utente ha autorizzato il push su main e chiesto di comunicare al worker
di NoWireOS-U di procedere con la fase 2 su Linux ed ESP. Controllati i sei
commit locali fino a `4094516` e la cronologia in uscita. Superati 40 test
e validazione delle 166 mappe. Il push riguarda il repository. Rimane
bloccata la release dei cataloghi. La conservazione delle definizioni in uso
va verificata nei consumatori con prove di aggiornamento.

### 2026-12-17 — Versioni per mappa e controllo delle release

Su richiesta dell’utente avviata la fase 1, con criterio uniforme per tutti
i produttori. Aggiunti indice locale per formato con nomi, alias e SHA-256,
ricerca esatta della versione nello storico, confronto fra cataloghi e blocco
prima della scrittura degli asset se una voce pubblicata cambia o scompare.
Il tag di rilascio di riferimento è scelto automaticamente. Nessuna deroga
per i profili rinominati. Le procedure sono nel README.

Rispetto al tag locale `v2026.12.16.17` (`f11583f`) il candidato di `b3633ce`
aggiunge 36 profili e modifica 49 voci nel v1 e 51 nel v2. Nel v2 25 variazioni
riguardano solo il collegamento al check. Verificati il blocco della release,
la risoluzione esatta di tutte le 121 e 122 voci precedenti nello storico
locale, i 40 test e gli hash invariati dei cataloghi candidati. Nessun
confronto con dispositivi reali o asset remoti. Prima della distribuzione
separare le varianti dalle mappe pubblicate e predisporre nei consumatori
il salvataggio della definizione installata. Nessuna modifica ai consumatori,
nessun tag, push o pubblicazione.

### 2026-12-17 — Confronto delle generazioni Huawei e prova di aggiornamento

Confrontate le specifiche SUN2000 del 2017, 2021 e 2023 e SUN2000MB del
2024 con le mappe di `62a3178`. Su indicazione dell’utente adottati codice
firmware quando univoco, altrimenti revisione Modbus e data esplicita del
documento. Conservati quattro nomi storici come alias in entrambi i formati.
Separati i profili storici e MB in sola lettura, aggiunto il controllo storico,
corretti i campi delle stringhe, identificazione ed energie del contatore e
aggiornati i due vocabolari. Dettagli delle variazioni nel §20 di REPORT.md.

Superati 34 test. Verificate le scritture rispetto al catalogo precedente e
simulato in isolamento il caricamento Linux con NoWireOS-U `6a9d3b8`.
Tre vecchi nomi usano profili incorporati e uno non viene risolto. Prima
del rilascio restano da verificare la migrazione dei nomi e delle variabili
nei consumatori e la compatibilità sui dispositivi reali. Nessun intervento
sui consumatori, nessuna distribuzione.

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
