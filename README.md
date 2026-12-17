# Modbus-Maps

Fonte unica delle **mappe Modbus** usate da IOTGate, NoWireOS-U e Fieldbus-Toolkit.
Una mappa corretta o aggiunta qui arriva alle tre applicazioni con una nuova release,
senza ricompilarle: il motore Modbus resta nel codice delle applicazioni, le mappe sono dati.

Il contenuto iniziale unisce i cataloghi di NoWireOS-U, IOTGate, Fieldbus-Toolkit (proposta Contrel)
e il confronto con i decoder lato server di PVPortal: vedi `REPORT.md`.

I protocolli proprietari (Aurora, Refusol, SMA YASDI, Fronius web, Itron) restano nel codice
delle applicazioni e non fanno parte di questo repository.

## Repository e release pubblici

- Repository **pubblico** `somotechsrl/Modbus-Maps`: mappe, strumenti, storia e release sono
  consultabili e scaricabili da chiunque, **senza chiave**.
- Le applicazioni scaricano anonimamente l'ultima release
  (`https://api.github.com/repos/somotechsrl/Modbus-Maps/releases/latest`, asset `manifest.json`
  e `catalog.json` per il formato 1, `manifest-v2.json` e `catalog-v2.json` per il formato 2:
  vedi «Due pacchetti») e accettano il pacchetto solo se dimensione, SHA-256, versione e numero di
  mappe corrispondono al manifest. Le richieste anonime a GitHub sono limitate (60 all'ora per
  indirizzo): aggiornare su richiesta o con intervalli ampi.
  - **Fieldbus-Toolkit**: aggiornamento su azione esplicita dell'utente.
  - **IOTGate**: scarica e verifica la release, poi la distribuisce ai datalogger.
  - **NoWireOS-U**: i datalogger ricevono il pacchetto da IOTGate
    (`/api/nowireos/modbus/manifest` e `/catalog/<version>`), che lo verifica.
- Stato dei consumatori: vedi `REPORT.md` (adeguamenti ancora da fare).

### Cosa non deve mai entrare nel repository

Tutto è pubblico, comprese provenance, note, dubbi e cronologia Git:

- nessun nome di impianto, cliente o persona, nessun indirizzo IP o nome host, nessun numero di
  serie di impianto, nessun riferimento commerciale, nessuna credenziale;
- nessun URL di repository privati: le fonti interne si citano solo con progetto, percorso e commit;
- nessun PDF o documento dei costruttori (diritti d'autore): solo titolo, URL pubblico e SHA-256.

`tools/build.py` controlla **ogni file** del repository con le espressioni di
`config/forbidden-patterns.txt` (indirizzi, e-mail, repository privati, credenziali) e con
l'elenco **privato** dei nomi da escludere, che per ovvie ragioni sta fuori dal repository:
file indicato da `MODBUS_MAPS_PRIVATE_WORDS` oppure `~/.config/modbus-maps/private-words.txt`
(una parola o frase per riga, confronto a parola intera senza distinzione di maiuscole).
Senza quell'elenco la validazione avvisa; per le release (`--release`) è obbligatorio.

## Struttura

```text
maps/<family>/<name>.json   una mappa per file (sorgente da modificare)
config/forbidden-patterns.txt  contenuti vietati in ogni file (regole generiche)
tools/build.py              validazione e generazione del pacchetto
tools/test_build.py         test (unittest, solo libreria standard)
dist/                       pacchetto generato (ignorato da Git, allegato alle release)
REPORT.md                   rapporto dell'unificazione iniziale e dubbi aperti
```

### Formato di una mappa

```json
{
  "name": "acme-m1",
  "directory": "acme/m1",
  "family": "acme",
  "firm": "Acme",
  "model": "M1",
  "description": "Contatore trifase Acme M1",
  "status": "active",
  "source": "Acme M1 Modbus protocol v1.2, https://…",
  "reads": [
    {"function": 3, "registers": "4096:4 4110"},
    {"function": 1, "registers": "0:8"}
  ],
  "decoder": {
    "kind": "meter",
    "model": "M1",
    "fields": [
      {"name": "voltage_l1", "function": 3, "regs": [4096, 4097], "type": "ulong", "factor": 0.1, "unit": "V"},
      {"name": "digital_output_1", "function": 1, "regs": [0], "type": "bool", "factor": 1, "unit": null}
    ]
  },
  "writes": [
    {"name": "reset_energy", "function": 6, "regs": [4200], "type": "unsigned", "factor": 1, "unit": null, "values": [{"value": 1, "label": "azzera"}], "description": "Azzeramento energie (doc. pag. 9)"}
  ],
  "provenance": {
    "sources": [{"project": "…", "path": "…", "commit": "…"}],
    "documents": [{"title": "…", "url": "…", "sha256": "…"}],
    "verification": "documento",
    "notes": "…",
    "doubts": ["…"]
  }
}
```

Tre sezioni operative, nello stesso file: **`reads`** (letture: funzione e blocchi di registri
«puri»), **`decoder`** (decodifica dei campi letti) e **`writes`** (punti scrivibili).

Regole (controllate da `tools/build.py`):

| Campo | Regola |
|---|---|
| `name` | stabile, unico, `[a-z0-9-]`, massimo 64; il file è `maps/<family>/<name>.json`. Non rinominare: le configurazioni dei datalogger lo usano. |
| `status` | `active` e `deprecated` entrano nel pacchetto (sui datalogger ogni mappa del pacchetto è eseguibile); `draft` resta solo nel repository. |
| `source` | facoltativo: documento di riferimento in breve (titolo e URL pubblico). |
| `reads` | elenco non vuoto di letture `{"function", "registers"[, "extent"]}`, **una per funzione** (1 bobine, 2 ingressi digitali, 3 holding, 4 input register). `extent` solo `"auto"`. |
| `reads[].registers` | blocchi `addr[:count]` decimali separati da uno spazio, **indirizzi a base zero sul filo** (PDU), `addr + count ≤ 65536`. Il motore divide le richieste a 125 registri. |
| `decoder` | facoltativo; chiavi ammesse: `kind`, `class_name`, `model`, `rated_power_w`, `fields`. |
| `fields[]` | chiavi ammesse: `name`, `function`, `regs`, `type`, `factor`, `unit` (anche `null`). `name` dal **vocabolario comune** (sotto) e `unit` uguale alla sua unità canonica. `function` è obbligatoria solo con più letture (con una sola si sottintende). `regs` elenca ogni parola in ordine di significatività (anche non contigue) e deve essere coperto dai blocchi letti con quella funzione. Con le funzioni 1 e 2 il campo è `bool` a un solo indirizzo. |
| `type` | semantica di IOTGate `modbus_postprocessor`: `unsigned`, `signed` (1 parola); `ulong`, `long`/`slong` (2 parole, alta per prima), `ulong_cdab`, `long_cdab`, `slong_cdab` (bassa per prima); `uint64`, `int64` (4 parole); `float_abcd`, `float_badc`, `float_cdab`, `float_dcba` (attenzione: IEEE-754 con parola alta per prima è `float_dcba`, con parola bassa per prima `float_badc`); `string` (n parole ASCII). |
| `role` | facoltativo, solo `"check"`: marca esplicitamente una **mappa di check rapido**, indipendentemente dal nome. Obbligatorio per ogni mappa indicata da un `check` e ammesso solo se almeno una mappa la indica; una mappa con `role` non ha a sua volta un `check`. Solo nel pacchetto v2. |
| `check` | facoltativo: nome della **mappa di check rapido** del dispositivo (una sola richiesta di lettura, solo collaudo). Deve esistere, non avere a sua volta un `check` ed essere nel pacchetto se lo è la mappa completa. Più mappe complete possono condividere la stessa mappa di check. Entra nel pacchetto; Fieldbus-Toolkit la usa con «Check rapido». |
| `aliases` | facoltativo, solo per un **cambio di nome della stessa mappa** (stesso modello, stessa versione). Mai per unire modelli o versioni diverse: ognuno è un driver distinto. Ogni alias è unico, non è il nome di un'altra mappa e non si usa in `check`. I [profili Huawei](REPORT.md#20-profili-huawei-e-compatibilità) mantengono i nomi storici. Prima di distribuirli verificare la risoluzione degli alias nei consumatori. |
| `writes` | facoltativo: **registri e bobine scrivibili** (setpoint, limiti, comandi), separati da `reads`, che resta di sola lettura. Ogni voce: `name`, `function` (5 bobina singola, 6 registro singolo, 16 più registri), `regs` (indirizzi contigui a base zero), `type` (come sopra; `bool` per la funzione 5), `factor` e `unit` (valore scritto = valore / `factor`), `description`; facoltativi `min`/`max` in unità ingegneristiche, `values` (elenco `{"value", "label"}` per i valori ammessi in unità ingegneristiche) e `persistent` (`true` se finisce in memoria non volatile: non scriverlo ciclicamente). Entra nel pacchetto; i motori di lettura lo ignorano. |
| `provenance` | non entra nel pacchetto. `verification`: `documento`, `simulatore`, `dispositivo` o `non verificato`. Fonti con `commit` (o `commit: null` e `sha256` se il file non era versionato). |
| testi | nessun dato di impianto, cliente o persona, nessun indirizzo o host (vedi sopra). |

Non sono ammessi altri campi nelle sezioni: la validazione rifiuta le chiavi sconosciute.

### Vocabolario comune dei campi

`config/fields_it.json` è il riferimento per i nomi dei campi decodificati: ogni voce ha nome
canonico, unità canonica, classe d'uso e descrizione. Il set inglese è un file separato,
`config/fields_en.json` (`"language": "en"`), con gli stessi nomi, unità e ordine: cambiano
solo descrizioni, classi e regole, e `build.py` rifiuta i due file se non sono allineati; gli schemi con `{n}` coprono ingressi,
stringhe, canali e fasce. È allineato ai nomi standard di IOTGate (prima la grandezza, poi la
specifica: `power_active_l1`, `energy_active_import_total`, `voltage_l1_l2`,
`current_dc_string_3`, `device_serial`…). Regole:

- fasi `_l1`, `_l2`, `_l3`; tensioni concatenate `_l1_l2`, `_l2_l3`, `_l3_l1`;
- `<nome>_sf`: fattore di scala SunSpec del campo `<nome>` (unità `null`);
- `<nome>_unit_<n>`: stessa grandezza dell'apparecchio n di un gateway con più apparecchi;
- `x_<nome>`: campo proprio di un costruttore (codici, bit, registri di servizio), unità libera;
- unità canoniche (W, var, VA, Wh, varh, VAh, V, A, Hz, °C, %, Ω, h…): le scale si portano con
  `factor` (kW → W, kWh → Wh), mai cambiando i registri letti.

Le scritture hanno una sezione propria del vocabolario (`writes` e `write_patterns`: setpoint,
comandi, configurazione, comunicazione, orologio, batteria), con le stesse regole: per esempio
`power_active_limit_percent` (%), `power_grid_export_limit` (W), `power_reactive_setpoint` (var),
`reset_energy`, `ct_primary` (A), `baud_rate_port_<n>`; tempi in secondi. Con le scale si
convertono anche `min`, `max` e `values[].value`. La codifica divide una sola volta per
`factor`. Per esempio 300 s con fattore 60 corrispondono al codice 5. Limiti e opzioni
devono essere rappresentabili dal tipo, senza arrotondare i codici interi. In assenza
di `persistent` la persistenza è sconosciuta. Non dedurre che la scrittura sia ciclica.

`tools/build.py` rifiuta nomi fuori vocabolario e unità diverse da quella canonica. Un nome
nuovo si aggiunge prima al vocabolario, con descrizione e unità; il vocabolario è incluso nel
pacchetto v2 (`vocabulary`).

### Due pacchetti

Dagli stessi sorgenti `tools/build.py` genera due pacchetti, pubblicati insieme in ogni release:

| Pacchetto | Asset | Contenuto |
|---|---|---|
| formato 1 | `manifest.json`, `catalog.json` | formato originale per i consumatori attuali: ogni mappa con `modbus` (`function`, `registers`, `source`, `decoder`), senza `writes` né campi `function` nel decoder. Contiene solo le mappe con **una sola** funzione di lettura; le altre sono elencate da `--check` come escluse dal v1. Byte per byte identico al pacchetto precedente alla migrazione. |
| formato 2 | `manifest-v2.json`, `catalog-v2.json` | `{"schema_version":2,"vocabulary":{…},"maps":[…]}` con `source`, `reads`, `decoder`, `writes`, `check`, `aliases`: tutte le mappe pubblicate. |

I consumatori passano al formato 2 ciascuno nel proprio repository.

### Mappe di verifica (`-check`)

Il collegamento `check` indica il collaudo appropriato. Il consumatore segue questo
collegamento senza dedurlo dal nome. Un check contiene una sola richiesta fissa di
massimo 125 indirizzi, senza scritture. Può leggere identità o stato, una misura, oppure
solo parole grezze se il significato dipende dal layout o manca un decoder. Una risposta
conferma la comunicazione per quel blocco. Verificare anche modello, firmware e profilo
prima dei comandi. `sunspec-common-check` verifica l'intestazione comune SunSpec.

La funzione deve appartenere alla mappa completa. A parità di nome o di parole usate
nei decoder, il validatore confronta nome, indirizzi ordinati, funzione, tipo, scala e
unità. I tipi `long` e `slong` sono equivalenti anche nella variante `_cdab`.
Il check può includere registri di identificazione assenti dalla telemetria.

### Controlli di coerenza dei sorgenti

Il validatore rifiuta chiavi JSON ripetute, blocchi sovrapposti nella stessa funzione,
fattori nulli o non finiti e scritture sovrapposte nello stesso spazio di indirizzi.
FC06 e FC16 condividono i registri di mantenimento. FC05 usa lo spazio delle bobine.

Per i decoder statici, dichiarare in `provenance` le seguenti informazioni quando presenti.
Entrambe restano fuori dai pacchetti e devono coincidere con il contenuto della mappa.

- `shared_fields` elenca gruppi di nomi nell'ordine dei campi, per esempio
  `[["power_dc","power_dc_mppt_1"]]`. Sono ammesse solo interpretazioni identiche
  per funzione, parole, ordine, tipo, scala e unità.
- `raw_blocks` elenca per funzione i blocchi interamente privi di campi, nello stesso
  ordine e formato delle letture, per esempio `[{"function":3,"registers":"41:4 46:4"}]`.
  Le mappe interamente grezze e quelle a layout non richiedono questa dichiarazione.

## Aggiungere o correggere una mappa

1. Creare/modificare `maps/<family>/<name>.json` partendo dal documento del costruttore;
   registrare documento (URL pubblico e SHA-256 del PDF, senza aggiungere il PDF) e verifica in `provenance`.
2. Riportare in `doubts` ogni deduzione (funzione, ordine delle parole, scale, unità).
3. `python3 tools/build.py --format` (formato canonico: un campo del decoder per riga).
4. `python3 -I tools/test_build.py` e `python3 tools/build.py --check` (con l'elenco privato disponibile).
5. Commit e pull request. Le scritture vanno solo in `writes`, documentate dal costruttore
   (pagina o sezione nella `description`), mai in `reads`.

### Decoder a layout (estensioni)

Alcuni gateway espongono un'area la cui composizione dipende dall'impianto (per esempio
Higeco GWC: N inverter, poi protezione e contatore). Il decoder la descrive con `layout` e
`blocks` al posto di `fields`:

- `layout`: `type` (motore che la interpreta), `inverters` (blocchi alternativi ripetuti N volte
  dal registro 0), `tail` (blocchi che seguono, in ordine), `anchor` (blocco di `tail` con
  `signature`, usato per riconoscere profilo e N);
- `blocks.<nome>`: `kind`, `description`, `size` (registri), `signature` facoltativa
  (`{campo: [minimo, massimo]}`, valori interi attesi) e `fields` con `regs` **relativi al blocco**.

Una sola lettura (funzione 3 o 4, di solito `"extent": "auto"`). Queste mappe sono solo nel
pacchetto v2: il v1 non le può esprimere. I consumatori che non hanno il motore del layout
indicato da `type` le riconoscono dalla presenza di `decoder.layout` e le saltano.

## Versioni delle mappe e compatibilità

Una configurazione esistente deve continuare a usare la stessa definizione.
Per esempio, per recuperare la vecchia `huawei-default` occorre la versione
della mappa effettivamente installata. Nel catalogo candidato il solo alias
punta al nuovo profilo Issue 02. La scelta di quella versione richiede una
migrazione esplicita. Il repository da solo non cambia le configurazioni.

- `python3 -I tools/build.py` genera anche `dist/map-versions.json`. Per ogni
  formato, `names` associa nomi e alias al nome principale, `versions` associa
  il nome principale allo SHA-256 completo della singola voce pubblicata.
  Si usa la stessa serializzazione canonica UTF-8 del catalogo, con newline
  finale. Il formato e lo SHA-256 del catalogo identificano anche il contesto
  delle mappe di check e del vocabolario.
- `python3 -I tools/build.py --compare latest` confronta entrambi i formati
  con il tag di release locale più recente. Per un audit si può indicare
  anche un tag o commit specifico con sorgenti v2. Il comando ricostruisce
  i cataloghi di riferimento con il generatore corrente dai dati Git in
  `dist/history/<commit>/`, senza eseguire il codice del tag. Verificare
  gli hash rispetto ai manifest distribuiti prima di una migrazione.
  `dist/compatibility.json` registra i due hash di catalogo, i motivi e
  `blocks_release`. Il rapporto vale solo per gli hash indicati.
- `tools/compatibility.py` offre `resolve(document, name, sha256, history=...)`.
  Con una versione richiesta cerca una corrispondenza esatta nello stesso
  formato e solleva `KeyError` se manca. Senza versione consulta soltanto il
  catalogo corrente. Per configurazioni senza hash occorre acquisire prima
  la definizione installata. In caso di dubbio mantenere il catalogo locale.
- `python3 -I tools/build.py --release --check` esegue il controllo vincolante
  senza scrivere file. Aggiornare i tag locali prima del controllo e creare
  il nuovo tag solo dopo il suo superamento. Anche `--release` verifica
  automaticamente l’ultimo tag. Senza riferimento valido la release si ferma.

| Livello | Significato |
|---|---|
| Verde | Nuovo profilo o campi aggiuntivi |
| Giallo | Cambio di nome, alias, ordine, metadati o descrizione del vocabolario |
| Rosso | Rimozione, alias perso, fusione, cambio operativo, unità o classe del vocabolario modificata |

Il livello descrive la differenza. Per ogni produttore il rilascio blocca
qualsiasi modifica alla voce già pubblicata, anche un campo aggiunto, e
ogni voce rossa. Conservare il profilo precedente e aggiungere la variante
con nome distinto. Un nome già occupato non può anche essere alias di una
variante. Indice, storico e rapporto restano locali e fuori dagli asset.
La verifica strutturale richiede comunque un riscontro sul significato fisico
delle misure e sulle versioni effettivamente installate.

## Release

1. Su `main` pulito: `python3 tools/build.py --release` genera
   - `dist/catalog.json`: `{"schema_version":1,"maps":[…]}` con i soli campi del pacchetto 1
     (`name, directory, family, firm, model, description, modbus, status`, `check`, `aliases`),
     ordinato per nome, JSON compatto e deterministico, identico nel formato a NoWireOS-U
     `export_modbus_bundle.py`;
   - `dist/manifest.json`: `{"schema_version":1,"version":<sha256[:16]>,"sha256","size","map_count","bundle":"catalog.json","source_commit"}`;
   - `dist/catalog-v2.json` e `dist/manifest-v2.json`: stesso schema con `schema_version` 2 e
     `"bundle":"catalog-v2.json"`.
2. Tag `vAAAA.MM.GG` (seconda release dello stesso giorno: `vAAAA.MM.GG.2`, poi `.3`…).
3. Release GitHub pubblica sul tag con **esattamente** i quattro asset dei pacchetti più i due
   set del vocabolario, `config/fields_it.json` (italiano; lo stesso contenuto è in
   `catalog-v2.json`) e `config/fields_en.json` (inglese), solo consultazione:

   ```sh
   gh release create v2026.12.16 dist/manifest.json dist/catalog.json \
       dist/manifest-v2.json dist/catalog-v2.json config/fields_it.json config/fields_en.json \
       --repo somotechsrl/Modbus-Maps --title "Mappe Modbus 2026.12.16" --notes-file NOTE.md
   ```

4. Le applicazioni verificano dimensione, SHA-256, versione e numero di mappe rispetto al
   manifest prima di usare il pacchetto; in caso di errore restano sul pacchetto precedente
   o su quello incorporato.

La versione del pacchetto è il contenuto (`sha256[:16]`): ricostruire la stessa sorgente
produce gli stessi byte. Non ripubblicare un tag esistente con contenuto diverso.
