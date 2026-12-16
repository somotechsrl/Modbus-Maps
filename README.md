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
  e `catalog.json`) e accettano il pacchetto solo se dimensione, SHA-256, versione e numero di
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
  "modbus": {
    "function": 3,
    "registers": "4096:4 4110",
    "source": "Acme M1 Modbus protocol v1.2, https://…",
    "decoder": {
      "kind": "meter",
      "model": "M1",
      "fields": [
        {"name": "voltage_l1_n", "regs": [4096, 4097], "output": "voltage_l1_n", "type": "ulong", "factor": 0.1, "unit": "V"}
      ]
    }
  },
  "provenance": {
    "sources": [{"project": "…", "path": "…", "commit": "…"}],
    "documents": [{"title": "…", "url": "…", "sha256": "…"}],
    "verification": "documento",
    "notes": "…",
    "doubts": ["…"]
  }
}
```

Regole (controllate da `tools/build.py`):

| Campo | Regola |
|---|---|
| `name` | stabile, unico, `[a-z0-9-]`, massimo 64; il file è `maps/<family>/<name>.json`. Non rinominare: le configurazioni dei datalogger lo usano. |
| `status` | `active` e `deprecated` entrano nel pacchetto (sui datalogger ogni mappa del pacchetto è eseguibile); `draft` resta solo nel repository. |
| `modbus.function` | 1–4, solo lettura. |
| `modbus.registers` | blocchi `addr[:count]` decimali separati da uno spazio, **indirizzi a base zero sul filo** (PDU), `addr + count ≤ 65536`. Il motore divide le richieste a 125 registri. |
| `modbus` | chiavi ammesse: `function`, `registers`, `source`, `extent` (solo `"auto"`), `decoder`. |
| `decoder` | chiavi ammesse: `kind`, `class_name`, `model`, `rated_power_w`, `fields`. |
| `fields[]` | chiavi ammesse: `name`, `regs`, `output` (facoltativa), `type`, `factor`, `unit` (anche `null`). `regs` elenca ogni parola in ordine di significatività (anche non contigue) e deve essere coperto dai blocchi letti. |
| `type` | semantica di IOTGate `modbus_postprocessor`: `unsigned`, `signed` (1 parola); `ulong`, `long`/`slong` (2 parole, alta per prima), `ulong_cdab`, `long_cdab`, `slong_cdab` (bassa per prima); `uint64`, `int64` (4 parole); `float_abcd`, `float_badc`, `float_cdab`, `float_dcba` (attenzione: IEEE-754 con parola alta per prima è `float_dcba`, con parola bassa per prima `float_badc`); `string` (n parole ASCII). |
| `check` | facoltativo: nome della **mappa di check rapido** del dispositivo (una lettura breve di identità o stato e una misura viva, solo collaudo). Deve esistere, non avere a sua volta un `check` ed essere nel pacchetto se lo è la mappa completa. Più mappe complete possono condividere la stessa mappa di check. Entra nel pacchetto; Fieldbus-Toolkit la usa con «Check rapido». |
| `aliases` | facoltativo: nomi precedenti della **stessa definizione** (una mappa, una definizione: niente doppioni). Ogni alias è unico, non è il nome di un'altra mappa e non si usa in `check` (indicare il nome canonico). Nel pacchetto la mappa canonica porta `aliases` e, per compatibilità con i consumatori che non risolvono ancora gli alias, `tools/build.py` genera per ciascun alias una voce identica con `name` = alias e `alias_of` = nome canonico. Un nome rinominato o unito a un'altra mappa diventa un alias, mai una cancellazione. |
| `provenance` | non entra nel pacchetto. `verification`: `documento`, `simulatore`, `dispositivo` o `non verificato`. Fonti con `commit` (o `commit: null` e `sha256` se il file non era versionato). |
| testi | nessun dato di impianto, cliente o persona, nessun indirizzo o host (vedi sopra). |

Non sono ammessi altri campi in `modbus`, `decoder` e `fields[]`: Fieldbus-Toolkit rifiuta i pacchetti con chiavi sconosciute.

### Mappe di verifica (`-check`)

Per molti dispositivi esiste anche una mappa `<nome>-check`: una sola richiesta documentata,
breve, con identità o stato e una misura viva. Serve a collaudare la comunicazione con il
dispositivo (indirizzo, funzione, ordine delle parole) prima di usare la mappa di
telemetria; `sunspec-common-check` vale per qualsiasi dispositivo SunSpec.
La mappa completa indica la propria mappa di verifica con `check`: i consumatori seguono
questo collegamento e non deducono nulla dal nome.

## Aggiungere o correggere una mappa

1. Creare/modificare `maps/<family>/<name>.json` partendo dal documento del costruttore;
   registrare documento (URL pubblico e SHA-256 del PDF, senza aggiungere il PDF) e verifica in `provenance`.
2. Riportare in `doubts` ogni deduzione (funzione, ordine delle parole, scale, unità).
3. `python3 tools/build.py --format` (formato canonico: un campo del decoder per riga).
4. `python3 -I tools/test_build.py` e `python3 tools/build.py --check` (con l'elenco privato disponibile).
5. Commit e pull request; mai mappe con comandi di scrittura.

Le mappe che richiedono codice dedicato del decoder (per esempio `decoder.layout` del
gateway Higeco GWC) sono **estensioni**: per ora sono escluse dal repository e dal pacchetto
e restano nel catalogo di NoWireOS-U, finché non sarà definito un modello per descriverle.

## Release

1. Su `main` pulito: `python3 tools/build.py --release` genera
   - `dist/catalog.json`: `{"schema_version":1,"maps":[…]}` con i soli campi del pacchetto
     (`name, directory, family, firm, model, description, modbus, status`), ordinato per nome,
     JSON compatto e deterministico, identico nel formato a NoWireOS-U `export_modbus_bundle.py`;
   - `dist/manifest.json`: `{"schema_version":1,"version":<sha256[:16]>,"sha256","size","map_count","bundle":"catalog.json","source_commit"}`.
2. Tag `vAAAA.MM.GG` (seconda release dello stesso giorno: `vAAAA.MM.GG.2`, poi `.3`…).
3. Release GitHub pubblica sul tag con **esattamente** gli asset `manifest.json` e `catalog.json`:

   ```sh
   gh release create v2026.12.16 dist/manifest.json dist/catalog.json \
       --repo somotechsrl/Modbus-Maps --title "Mappe Modbus 2026.12.16" --notes-file NOTE.md
   ```

4. Le applicazioni verificano dimensione, SHA-256, versione e numero di mappe rispetto al
   manifest prima di usare il pacchetto; in caso di errore restano sul pacchetto precedente
   o su quello incorporato.

La versione del pacchetto è il contenuto (`sha256[:16]`): ricostruire la stessa sorgente
produce gli stessi byte. Non ripubblicare un tag esistente con contenuto diverso.
