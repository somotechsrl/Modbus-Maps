# Rapporto di unificazione delle mappe Modbus

Unificazione iniziale del 2026-12-16. Le fonti sono progetti interni, citati solo con nome,
percorso e commit; sono state lette in sola lettura (nessun database, nessun segreto).
Questo rapporto è pubblico: i dettagli che riguardano impianti o clienti sono in un
rapporto interno separato, fuori dal repository.

Pacchetto generato da questa bozza (`python3 tools/build.py`; nessun `source_commit`
perché la cartella non è ancora un repository Git):

| | |
|---|---|
| mappe nel repository | 81 (79 `active`, 1 `deprecated`, 1 `draft`) |
| mappe nel pacchetto | 80 |
| `version` | `6a862172e97b803a` |
| `sha256` | `6a862172e97b803a701d5a3f312562a8b5e93a6dafdb1fdddc099b41aaf1514c` |
| dimensione | 99 642 byte |

Compatibilità verificata eseguendo i validatori reali dei consumatori sul pacchetto:
IOTGate `modbus_catalog.load_catalog` (OK, 80 mappe) e NoWireOS-U
`nowireos_linux.modbus_catalog.ModbusCatalogUpdater.validate` (OK, 80 mappe).
Fieldbus-Toolkit `catalog::verify` (Rust) **non** è stato eseguito: `tools/build.py`
applica le stesse regole (chiavi ammesse, lunghezze dei testi, funzione 1–4, blocchi, campi)
in modo più restrittivo.

## 1. Inventario per fonte

| Fonte | Revisione | Contenuto | Uso |
|---|---|---|---|
| NoWireOS-U `shared/drivers/catalog.json` | `00d9294` | 69 driver: 63 Modbus (62 eseguibili + `contrel-ems` non eseguibile), 6 proprietari | fonte autorevole; 62 mappe riprese |
| ↳ di cui estensioni | | 1: `higeco-gwc` (`decoder.layout`/`blocks`/`value`, `batch`) | **esclusa** |
| NoWireOS-U `shared/drivers/dist/catalog.json` | `815ebe7` (2026-12-12) | pacchetto vecchio, 61 mappe | identico per le mappe comuni; solo confronto |
| NoWireOS-U-Config `modbus-catalog` | `6ab5cfb` (2026-11-16) | pacchetto pubblicato, 60 mappe | identico; mancano `contrel-emm-simplified` e `higeco-gwc`; solo confronto |
| IOTGate `workers/drivers/modbus_profiles.json` | `f1f6f71` | 2 profili: `goodwe-gw30k-mt` (identico a NoWireOS-U), `higeco-gwc` (estensione) | fonte aggiunta a GoodWe |
| IOTGate `import_solis_modbus_maps.py` | `f1f6f71` | `solis-default` (44 campi), `solis-hybrid` (58 campi); 16 nomi Solis obsoleti cancellati dall'importatore | decoder di `solis-default` (corretto, §3); bozza `solis-hybrid` |
| IOTGate `import_solax_modbus_maps.py` | `f1f6f71` | `solax-x3` (150 campi, «input map» X3-MEGA G2/X3-FORTH V1.1) | nuova mappa `solax-x3` |
| IOTGate `import_sma_sunspec_modbus_map.py` | `f1f6f71` | `sma-sunspec` generata da 25 modelli SunSpec | **esclusa** (§4) |
| PVPortal `pvportal/native_drivers/` | `b4aec03` | 44 classi generate dal vecchio PHP (`generated_modbus.json`, 1 fallita: `SGStringbox`), 6 classi scritte a mano in `modbus.py` (sostituiscono le generate per ABB PVS, Huawei, SMA SunSpec, Sungrow, IngBuro; in più Huawei DTSU666-H), `shared_modbus_profiles.json` (= profili NoWireOS-U GoodWe e Higeco) | decoder lato server: provenance di 37 mappe, correzione Solis, analisi §5 |
| PVPortal `tools/import_php_modbus.py`, `import_shared_modbus_profiles.py` | `b4aec03` | strumenti di estrazione/registrazione | solo lettura del meccanismo |
| Fieldbus-Toolkit `fieldbus_toolkit/catalog.json` | `a2c9fef` | 68 driver = NoWireOS-U senza `higeco-gwc`, identici | fonte aggiunta |
| Fieldbus-Toolkit `proposals/contrel/contrel-maps.json` | non versionata, sha256 `f55e955f…f08806` | 21 driver (4 sostituzioni, 17 nuovi, 441 campi), 7 mappe da mantenere, 60 registri esclusi, 14 modelli senza mappa | 21 mappe riprese |

Modelli SunSpec scaricati per la verifica di §4: `github.com/sunspec/models`, commit
`90b4a331dcca1d6eac69c1bead952fddcc5852e0`, `json/model_{1,11,12,101,103}.json`
(sha256 `04af1c08…`, `a2b99c84…`, `f32b2262…`, `9d223f5e…`, `5b5dd26a…`).

Da PVPortal sono stati letti solo indirizzi, tipi e scale dei registri delle classi Modbus:
nessun dato commerciale o di impianto, e gli script di configurazione degli impianti non sono stati usati.

## 2. Mappe finali

Per famiglia (81): abb 2, aros 1, astrid 2, **contrel 28**, elsist 1, energyteam 1, friem 1,
fronius 1, goodwe 1, huawei 5, ingburo 1, ingecon 1, ingeteam 2, kernel 2, kostal 1, omron 1,
seneca 2, setecna 1, siel 2, sma 1, socomec 2, sofar 1, solaredge 1, solarlog 1, solax 1,
solis 2, sunaway 1, sungrow 1, sunguard 2, sunmeter 1, sztyft 2, tecnint 1, tem 1,
weidmuller 2, xantrex 1, zucchetti 4.

Verifica: 2 `dispositivo` (`solis-default`, `contrel-emm-simplified`), 33 `documento`,
46 `non verificato` (catalogo legacy PVLogger senza documento, `friem-recon-alt`, bozza Solis ibrida).
25 mappe hanno un decoder.

Legenda origine: NW = NoWireOS-U, TK = copia nel Toolkit, IG = IOTGate, PV = PVPortal
(decoder lato server), proposta Contrel = `proposals/contrel`. Fn = funzione Modbus.

| Mappa | Fn | Stato | Origine | Verifica | Campi decoder | Dubbi |
|---|---|---|---|---|---|---|
| `abb-pro33` | 3 | active | NW + TK + PV | non verificato | — | — |
| `abb-pvsxxx` | 3 | active | NW + TK + PV | non verificato | — | — |
| `aros-default` | 3 | active | NW + TK + PV | non verificato | — | — |
| `astrid-array` | 3 | active | NW + TK + PV | non verificato | — | — |
| `astrid-copernico` | 3 | active | NW + TK + PV | non verificato | — | — |
| `contrel-ctt4` | 3 | active | NW + TK + proposta Contrel | documento | 14 | 2 |
| `contrel-ctt8` | 3 | active | NW + TK + proposta Contrel | documento | 26 | 1 |
| `contrel-elr-1ch` | 3 | active | proposta Contrel | documento | 6 | 1 |
| `contrel-elr-4c` | 3 | active | proposta Contrel | documento | 9 | — |
| `contrel-elr-52as` | 3 | active | proposta Contrel | documento | 6 | 1 |
| `contrel-elr-d2v` | 3 | active | proposta Contrel | documento | 5 | 1 |
| `contrel-ema` | 3 | active | NW + TK | non verificato | — | — |
| `contrel-ema-n` | 3 | active | proposta Contrel | documento | 34 | 1 |
| `contrel-emc` | 3 | active | proposta Contrel | documento | 41 | 1 |
| `contrel-eml-16` | 3 | active | proposta Contrel | documento | 20 | 1 |
| `contrel-emm` | 3 | active | NW + TK + proposta Contrel + PV | documento | 43 | 3 |
| `contrel-emm-4l` | 3 | active | NW + TK | non verificato | — | — |
| `contrel-emm-4l-96` | 4 | active | proposta Contrel | documento | 50 | 3 |
| `contrel-emm-dc` | 3 | active | proposta Contrel | documento | 16 | 1 |
| `contrel-emm-h-m` | 3 | active | proposta Contrel | documento | 45 | 3 |
| `contrel-emm-pv` | 3 | deprecated | NW + TK | non verificato | — | 1 |
| `contrel-emm-simplified` | 3 | active | NW + TK | dispositivo | — | — |
| `contrel-ems` | 3 | active | NW + TK + proposta Contrel | documento | 34 | 2 |
| `contrel-ems-96-pulse` | 3 | active | NW + TK | non verificato | — | — |
| `contrel-ems-d3` | 3 | active | proposta Contrel | documento | 21 | 1 |
| `contrel-emt-1c` | 3 | active | proposta Contrel | documento | 11 | 1 |
| `contrel-emu-2it` | 3 | active | proposta Contrel | documento | 13 | — |
| `contrel-emu-3ea` | 3 | active | proposta Contrel | documento | 31 | 3 |
| `contrel-emu-8di` | 3 | active | NW + TK | non verificato | — | — |
| `contrel-hri-r40` | 3 | active | proposta Contrel | documento | 6 | — |
| `contrel-ri-sm` | 3 | active | proposta Contrel | documento | 5 | 1 |
| `contrel-ttc-v-485` | 3 | active | proposta Contrel | documento | 5 | 1 |
| `elsist-slimline` | 3 | active | NW + TK + PV | non verificato | — | — |
| `energyteam-gsl` | 3 | active | NW + TK + PV | non verificato | — | — |
| `eteco-ema` | 3 | active | NW + TK | non verificato | — | — |
| `friem-recon-alt` | 3 | active | NW + TK + PV | non verificato | — | — |
| `fronius-dm` | 3 | active | NW + TK + PV | documento | — | — |
| `goodwe-gw30k-mt` | 3 | active | NW + TK + IG | documento | 24 | — |
| `huawei-default` | 3 | active | NW + TK | documento | — | — |
| `huawei-default-2023` | 3 | active | NW + TK + PV | documento | — | — |
| `huawei-dtsu666-h` | 3 | active | NW + TK + PV | documento | — | — |
| `huawei-minimal-2023` | 3 | active | NW + TK | documento | — | — |
| `huawei-sunspec` | 3 | active | NW + TK | non verificato | — | — |
| `ingburo-sirs485` | 4 | active | NW + TK + PV | non verificato | — | — |
| `ingecon-sunxxtl` | 4 | active | NW + TK + PV | non verificato | — | — |
| `ingeteam-sunpower` | 3 | active | NW + TK + PV | non verificato | — | — |
| `ingeteam-sunstring` | 3 | active | NW + TK + PV | non verificato | — | — |
| `kernel-st1` | 3 | active | NW + TK + PV | non verificato | — | — |
| `kernel-st21625` | 3 | active | NW + TK + PV | non verificato | — | — |
| `kostal-piko` | 3 | active | NW + TK | documento | — | — |
| `omron-default` | 3 | active | NW + TK + PV | non verificato | — | — |
| `seneca-s604` | 4 | active | NW + TK | non verificato | — | — |
| `seneca-z4ai` | 3 | active | NW + TK | non verificato | — | — |
| `setecna-mbotg` | 1 | active | NW + TK | non verificato | — | — |
| `siel-csp-12` | 3 | active | NW + TK + PV | non verificato | — | — |
| `siel-dsp-soleil` | 3 | active | NW + TK + PV | non verificato | — | — |
| `sma-sunspec` | 3 | active | NW + TK + PV | documento | — | 1 |
| `socomec-countis` | 3 | active | NW + TK | documento | — | — |
| `socomec-default` | 3 | active | NW + TK + PV | non verificato | — | — |
| `sofar-default` | 3 | active | NW + TK | non verificato | — | — |
| `solaredge-sunspec` | 3 | active | NW + TK + PV | documento | — | — |
| `solarlog-modbus` | 3 | active | NW + TK + PV | non verificato | — | — |
| `solax-x3` | 4 | active | IG | documento | 150 | 2 |
| `solis-default` | 4 | active | NW + TK + IG + PV | dispositivo | 31 | 3 |
| `solis-hybrid` | 4 | draft | IG | non verificato | 58 | 2 |
| `sunaway-tgxx` | 3 | active | NW + TK + PV | non verificato | — | — |
| `sungrow-default` | 4 | active | NW + TK + PV | documento | — | — |
| `sunguard-sensor` | 3 | active | NW + TK | non verificato | — | — |
| `sunguard-stringbox` | 3 | active | NW + TK | non verificato | — | — |
| `sunmeter-default` | 3 | active | NW + TK + PV | non verificato | — | — |
| `sztyft-md02` | 4 | active | NW + TK | non verificato | — | — |
| `sztyft-sht20` | 4 | active | NW + TK | non verificato | — | — |
| `tecnint-ems-sau-mbs` | 3 | active | NW + TK + PV | non verificato | — | — |
| `tem-sb-16` | 3 | active | NW + TK + PV | non verificato | — | — |
| `weidmuller-stringbox` | 3 | active | NW + TK + PV | non verificato | — | — |
| `weidmuller-stringbox-16` | 3 | active | NW + TK | non verificato | — | — |
| `xantrex-default` | 3 | active | NW + TK + PV | non verificato | — | — |
| `zucchetti-zcs-0140` | 3 | active | NW + TK + PV | non verificato | — | — |
| `zucchetti-zcs-hybrid` | 3 | active | NW + TK + PV | non verificato | — | — |
| `zucchetti-zcs-hybrid-v3` | 3 | active | NW + TK + PV | non verificato | — | — |
| `zucchetti-zcs-sunspec` | 4 | active | NW + TK | non verificato | — | — |

## 3. Duplicati, conflitti e pulizia

### Duplicati
- **`contrel-emm-pv` / `contrel-emm`**: la vecchia EMM-PV era identica alla vecchia EMM salvo i
  registri 13864/13872. La proposta Contrel prevede di deprecarla mantenendo il nome:
  resta con `status: deprecated` e i registri legacy (nessuna cancellazione).
- **`contrel-ems` / `contrel-ema-n`**: stessa mappa (stesso documento IM145.1), nomi diversi per
  famiglie di prodotto diverse, come voluto dalla proposta. Mantenute entrambe.
- **`sztyft-md02` / `sztyft-sht20`**: registri e funzione identici (4, `1:2`), sensori diversi. Mantenute.
- **`huawei-sunspec` / `zucchetti-zcs-sunspec`**: stessi registri `40070:48` ma funzione 3 contro 4. Mantenute.
- PVPortal `shared_modbus_profiles.json` è una copia dei profili NoWireOS-U (GoodWe identico, Higeco estensione).

### Conflitti tra fonti e risoluzione
| Mappa | Conflitto | Risoluzione |
|---|---|---|
| **`solis-default`** | IOTGate decodifica con gli indirizzi del documento; PVPortal (in produzione) decodifica gli stessi payload **un registro prima**: Pac 3004–3005, Pdc 3006–3007, energia totale 3008–3009, energia del giorno 3014, Uac 3033–3035, Iac 3036–3038, Temp 3041, Fac 3042, stato 3043, guasti 3095–3099 (IOTGate: 3005, 3007, 3009, 3015, 3034…, 3042, 3043, 3044, 3096–3100) | adottati gli indirizzi PVPortal: campi IOTGate spostati di −1 (13 coincidenze verificate più i 5 codici guasto, `output` = nomi PVPortal); registri letti invariati `3000:50`; 31 campi coperti, 13 esclusi perché fuori lettura (incluso `product_model`, ora 2999). **Le definizioni Solis già nel database IOTGate risultano spostate di un registro.** |
| `contrel-emm` | legacy NW legge registri singoli a metà dei valori a 32 bit | sostituita dalla proposta (IM150, 43 campi) |
| `contrel-ems` | NW non eseguibile | sostituita dalla proposta (IM145.1), ora `active` |
| `contrel-ctt4`, `contrel-ctt8` | NW senza temperature istantanee a 600 | sostituite dalla proposta; blocchi 768/784 legacy conservati |
| `sma-sunspec` | NW legge `40186:42`; PVPortal decodifica 40072–40107 (modello 101 a 40070); IG genera una catena di 25 modelli | registri NW invariati, nessun decoder; dubbio aperto |
| `solax-x3` | PVPortal `SolaxX3` decodifica registri 2–15 (protocollo SolaX diverso) | mappa IG (X3-MEGA G2) mantenuta; classe PVPortal non associata |
| `goodwe-gw30k-mt` | nessuno (decoder IG e PV identici a NW) | fonti aggiunte |

### Pulizia applicata
- Typo nei testi (solo `description`/`model`, mai nomi o registri): Astrif→Astrid, Kosta Pico→Kostal Piko
  (anche `model` Pico→Piko), Invereters→Inverters, Tempereture→Temperature (2), Solaredge Suspec→SolarEdge SunSpec;
  descrizione di `solis-default` resa esplicita.
- Registri normalizzati: `sunguard-sensor` `03:18`→`3:18`, `ingeteam-sunstring` doppio spazio rimosso.
- Unità `degC` della proposta Contrel uniformata a `°C` (come IOTGate).
- `huawei-minimal-2023`: chiave `publish_as` del catalogo NW non ammessa nel pacchetto, non riportata
  (già oggi l'export NW la scarta; sui datalogger resta quella del catalogo incorporato).
- Nessun nome di impianto o cliente nei testi: l'unico riferimento trovato era nella fonte di
  `higeco-gwc`, mappa esclusa. `tools/build.py` controlla tutti i file del repository con
  `config/forbidden-patterns.txt` e con l'elenco privato dei nomi, tenuto fuori dal repository.

## 4. Mappe escluse o non pubblicate

| Mappa | Fonte | Motivo |
|---|---|---|
| `higeco-gwc` | NW, IG, PV | estensione (`decoder.layout`, `batch`): richiede `higeco_gwc.py`; resta nel catalogo NW |
| `sma-sunspec` (versione IG) | IG | la catena mette in sequenza modelli alternativi (101/102/103, 120–123, 160 con un solo blocco ripetuto, 701–714): oltre il modello 101 gli indirizzi non corrispondono a un dispositivo reale. Le scale SunSpec sono applicate da IG per nome `<campo>_SF`, ma i nomi generati sono minuscoli (`m101_a_sf`) e un fattore vale per più campi: oggi i valori risultano non scalati. |
| `solis-hybrid` | IG | inclusa come `draft` (fuori dal pacchetto): funzione non registrata, documento non citato, possibile stesso scostamento di 1 della mappa di rete |
| 16 nomi Solis per modello | IG | già cancellati dall'importatore IG come obsoleti |
| 60 registri della proposta Contrel | proposta | float senza ordine delle parole documentato, energie EMS-D3 ambigue |
| 14 modelli Contrel senza mappa | proposta | nessuna mappa Modbus pubblicata |
| 9 classi PVPortal senza mappa di lettura | PV | `ContrelCvmE3`, `Danfoss`, `FriemReconStd`, `FroniusSunspec`, `IPEXX`, `RenuGWY00B.Sinvert`, `SolarMax`, `SolaxX3` (vedi sopra), `CustomMap` (vuota); `SGStringbox` non estratta. Senza funzione e blocchi di lettura noti non diventano mappe. |

## 5. PVPortal: decoder lato server

PVPortal non definisce cosa legge il datalogger: decodifica i payload `reg=funzione:inizio:valori`
con classi `Loader.ModBus.*`. L'associazione classe ↔ mappa è nel database PVPortal (non
consultato): qui è dedotta dal nome, salvo dove c'è un riscontro (test, README, `source` del catalogo).

**Scelta**: i decoder PVPortal **non** sono stati riportati nelle mappe (salvo l'uso degli indirizzi
Solis per la correzione e dei nomi PVPortal come `output`). Motivi:
1. associazione dedotta dal nome per 31 classi associate su 36;
2. il formato decoder del pacchetto non esprime soglie di validità (`trigger` 0xFFFF, `min`/`max`),
   allarmi a bit (`bitmask`, livelli), offset, scale SunSpec (`*_SF` in `postprocess`), stringhe
   (`sequence`), callback particolari (`byteLow/High`, `reg2String`, `hex2StringSwapped`, `mbregsum`,
   `absSignedWord`, `solis_serial`) e la divisione di un blocco in più dispositivi (Friem);
   convertirli darebbe valori non filtrati o incompleti;
3. oggi i consumatori trattano ogni `decoder` come profilo server: NoWireOS-U
   `export_decoder_profiles.py` li esporta tutti e PVPortal `import_shared_modbus_profiles.py`
   richiede `class_name` e rifiuta registrazioni in conflitto con le classi esistenti.

Ogni mappa associata riporta PVPortal nelle `sources` e una nota con i conteggi.
Colonne: definizioni = registri della classe; esprimibili = convertibili nei tipi del pacchetto;
coperte = esprimibili dentro i blocchi letti dalla mappa.

| Classe PVPortal | Mappa | Associazione | Definizioni | Esprimibili | Coperte | Non esprimibili |
|---|---|---|---|---|---|---|
| `ABBProXX` | `abb-pro33` | nome | 29 | 24 | 20 | allarme a bit |
| `ABBPvsXXX` (manuale) | `abb-pvsxxx` | test PVPortal | 14 | 14 | 13 | — |
| `AROS` | `aros-default` | nome | 17 | 14 | 14 | allarme a bit, callback mbregsum su 3 registri |
| `Astrid.ArrayMonitor` | `astrid-array` | nome | 72 | 30 | 30 | allarme a bit, callback reg2String su 10 registri |
| `Astrid.Copernico` | `astrid-copernico` | nome | 46 | 6 | 4 | allarme a bit, callback hex2StringSwapped su 5 registri |
| `ContrelCvmE3` | — | nessuna mappa di lettura | 7 | 7 | — | — |
| `ContrelEmm` | `contrel-emm` | nome | 2 | 2 | 2 | — |
| `CustomMap` | — | nessuna mappa di lettura | 0 | 0 | — | — |
| `Danfoss` | — | nessuna mappa di lettura | 14 | 13 | — | callback mbregsum su 3 registri |
| `ElsistSlimline` | `elsist-slimline` | nome | 2 | 2 | 2 | — |
| `EnergyTeamGSL` | `energyteam-gsl` | nome | 4 | 4 | 4 | — |
| `FriemRecon` | `friem-recon-alt` | source del catalogo NoWireOS-U | 36 | 36 | 36 | — |
| `FriemReconStd` | — | nessuna mappa di lettura | 36 | 36 | — | — |
| `FroniusDM` | `fronius-dm` | nome | 10 | 8 | 8 | allarme a bit |
| `FroniusSunspec` | — | nessuna mappa di lettura | 14 | 14 | — | — |
| `Huawei` (manuale) | `huawei-default-2023` | README PVPortal | 81 | 78 | 19 | allarme a bit |
| `HuaweiDTSU666H` (manuale) | `huawei-dtsu666-h` | README PVPortal | 12 | 12 | 12 | — |
| `IPEXX` | — | nessuna mappa di lettura | 23 | 8 | — | allarme a bit |
| `IngBuroSi` (manuale) | `ingburo-sirs485` | nome | 3 | 3 | 3 | — |
| `IngeconSunXXTL` | `ingecon-sunxxtl` | nome | 6 | 6 | 5 | — |
| `IngeteamSunPower` | `ingeteam-sunpower` | nome | 28 | 7 | 7 | allarme a bit |
| `IngeteamSunString` | `ingeteam-sunstring` | nome | 16 | 0 | 0 | callback byteHigh su 1 registri, callback byteLow su 1 registri |
| `KernelST1` | `kernel-st1` | nome | 26 | 26 | 18 | — |
| `KernelST21625` | `kernel-st21625` | nome | 18 | 18 | 17 | — |
| `Omron` | `omron-default` | nome | 10 | 6 | 6 | allarme a bit |
| `RenuGWY00B.Sinvert` | — | nessuna mappa di lettura | 6 | 4 | — | allarme a bit |
| `SMASunSpec` (manuale) | `sma-sunspec` | nome | 14 | 14 | 0 | — |
| `SielCSP12` | `siel-csp-12` | nome | 66 | 3 | 3 | allarme a bit |
| `SielDSPSoleil` | `siel-dsp-soleil` | nome | 29 | 5 | 5 | allarme a bit |
| `Socomec` | `socomec-default` | nome | 8 | 7 | 6 | callback hex2StringSwapped su 4 registri |
| `SolarMax` | — | nessuna mappa di lettura | 7 | 7 | — | — |
| `Solaredge` | `solaredge-sunspec` | nome | 14 | 14 | 13 | — |
| `Solarlog` | `solarlog-modbus` | nome | 2 | 2 | 2 | — |
| `SolaxX3` | — | decoder PVPortal di una mappa SolaX diversa (registri 2-15): non associato | 11 | 11 | — | — |
| `Solis` | `solis-default` | test PVPortal | 85 | 73 | 13 | allarme a bit, callback solis_serial su 4 registri |
| `SunMeter` | `sunmeter-default` | nome | 2 | 2 | 2 | — |
| `Sungrow` (manuale) | `sungrow-default` | nome | 5 | 5 | 4 | — |
| `TecnintEmsSauMbs` | `tecnint-ems-sau-mbs` | nome | 16 | 0 | 0 | callback absSignedWord su 1 registri |
| `TemSB16` | `tem-sb-16` | nome | 37 | 37 | 37 | — |
| `TgXX` | `sunaway-tgxx` | nome | 63 | 7 | 7 | allarme a bit |
| `WeidmullerSB` | `weidmuller-stringbox` | nome (anche weidmuller-stringbox-16?) | 42 | 42 | 42 | — |
| `Xantrex` | `xantrex-default` | nome | 28 | 9 | 9 | allarme a bit |
| `Zcs0140` | `zucchetti-zcs-0140` | nome | 16 | 10 | 10 | allarme a bit |
| `ZcsHybrid` | `zucchetti-zcs-hybrid` | nome | 51 | 51 | 51 | — |
| `ZcsHybridV3` | `zucchetti-zcs-hybrid-v3` | nome | 51 | 51 | 48 | — |

Le definizioni esprimibili usano comunque soglie `trigger`/`min`/`max` che andrebbero perse.

## 6. Dubbi aperti da far decidere

1. **Solis**: confermare su un inverter lo scostamento di 1 (PVPortal) e correggere le definizioni
   Solis nel database IOTGate; verificare i registri di identità 2999–3003. Estendere la lettura oltre
   `3000:50` per i campi esclusi?
2. **Sostituzioni Contrel sui datalogger**: `contrel-emm`, `contrel-ems`, `contrel-ctt4`, `contrel-ctt8`
   cambiano i registri letti dalle installazioni esistenti con mappe verificate solo da documento.
   Pubblicarle così o tenerle in `draft` fino al collaudo?
3. **17 nuove mappe Contrel** `active` con 20 dubbi (ordine delle parole dedotto, scale PF/cosφ,
   unità LMH, modalità BI-DIR, velocità predefinite): dettaglio in `doubts` di ogni file.
4. **`contrel-emm-pv`**: deprecata con la vecchia mappa errata; eliminarla o allinearla a `contrel-emm`?
   **`contrel-emm-simplified`** resta finché la nuova `contrel-emm` non è collaudata sul µD3.
5. **`solis-hybrid`**: confermare funzione, documento e indirizzamento, poi `active`.
6. **`solax-x3`**: pubblicata `active` (funzione 4 dall'«input map») ma mai letta da un datalogger;
   23 blocchi (solo intervalli contigui); `fault_time_*` come `string`?
7. **`sma-sunspec`**: tre definizioni incompatibili (40186:42, 40072–40107, catena IG): verificare la
   base su un inverter SMA; serve un modello per le scale SunSpec.
8. **Decoder PVPortal**: confermare le associazioni classe ↔ mappa (tabella §5) e decidere se estendere
   il formato del pacchetto (soglie, allarmi a bit, scale dinamiche) per portare qui anche i decoder
   server, oppure lasciarli in PVPortal. 9 classi PVPortal non hanno una mappa di lettura.
9. **46 mappe legacy PVLogger** senza documento: restano `non verificato`.
10. **Consumatori**: IOTGate (`modbus_catalog.py`) distribuisce oggi il catalogo dal checkout di
    `NoWireOs-U-Config` e va adeguato a scaricare le release pubbliche di Modbus-Maps;
    `export_decoder_profiles.py` (NW) va limitato ai profili con `class_name`, altrimenti l'import
    PVPortal fallisce per `solis-default`, `solax-x3` e le mappe Contrel; il catalogo incorporato di
    NW e del Toolkit va riallineato (NW non è stato toccato).
11. **Elenco privato dei nomi vietati**: completarlo e distribuirlo a chi prepara le release
    (`MODBUS_MAPS_PRIVATE_WORDS`); è obbligatorio con `tools/build.py --release`.
12. **Repository pubblico**: Fieldbus-Toolkit oggi scarica le release con una chiave; va adeguato al
    download anonimo (e IOTGate come al punto 10).
13. **PVPortal come consumatore**: previsto, da fare più avanti senza interventi immediati perché è in
    produzione; nel frattempo resta valida la scelta del §5 (decoder lato server in PVPortal).

## 7. Cross-check con i documenti pubblici dei costruttori (2026-12-16)

Ogni mappa è stata confrontata con i documenti pubblici dei costruttori (area download
ufficiale, CDN del costruttore, definizioni SunSpec ufficiali; in mancanza copie pubbliche,
segnalate nel titolo come «copia pubblica non ufficiale»). In `provenance.documents` sono
registrati titolo, URL e SHA-256; nessun PDF è nel repository. Ogni deduzione è in `doubts`.

Esito: 125 file (81 mappe di dispositivo + 44 mappe di verifica), 118 nel pacchetto.
Mappe di dispositivo: 46 `documento`, 2 `dispositivo`, 33 `non verificato`; 71 delle 74
pubblicate hanno un decoder (erano 25).

### Criteri applicati (le mappe devono restare utilizzabili)
- **Funzione Modbus invariata** sulle mappe di produzione anche quando il documento indica
  un'altra funzione (Weidmüller, Solar-Log: 4 invece di 3): la funzione documentata si prova
  con la mappa `-check`, poi si decide.
- **Blocchi modificati solo se la lettura attuale non poteva funzionare**: `contrel-ema` ed
  `eteco-ema` (letture di metà valore vietate da IM145.1, registri non documentati),
  `contrel-ems-96-pulse` (`8192:16` → `8192:8`, registri 8200–8207 inesistenti). Da collaudare.
- **Limite di richiesta non esprimibile**: EMC (IM154) ed EML-16 (IM165) ammettono al massimo
  32 registri per richiesta, ma i motori di NoWireOS-U, IOTGate e Fieldbus-Toolkit riuniscono
  i blocchi contigui fino a 125 registri: dividere i blocchi non serve. Blocchi lasciati
  invariati, dubbio registrato; serve un parametro di dimensione massima nel motore condiviso.
- **Decoder**: dal documento del costruttore dove esiste; altrimenti ripreso dalla classe
  PVPortal associata (21 mappe, `class_name` valorizzato, sola lettura di
  `pvportal/native_drivers` al commit `b4aec03`), con la stessa semantica (parole in ordine di
  significatività, `adjust` = `factor`, `float32` = `float_dcba`). Non riportati: soglie
  `trigger`/`min`/`max`, descrizioni dei bit (le parole di allarme diventano campi grezzi
  `<nome>_reg<registro>`), offset e callback `byteLow/High`, `reg2String`,
  `hex2StringSwapped`, `mbregsum`, `absSignedWord`, `solis_serial`.
- **SunSpec**: i decoder leggono i fattori `*_SF` come campi separati; i valori sono grezzi.
- **`solis-default`** (verificata sul dispositivo): decoder mantenuto, aggiunti 4 campi
  documentati. Il documento ufficiale Ver3.7 usa indirizzi già a base zero (frame `0x0BB7` =
  2999 «Product model»): **lo scostamento di 1 del §6.1 è risolto, gli indirizzi sono corretti.**
- Ancora senza decoder: `setecna-mbotg` (coil, funzione 1), `ingeteam-sunstring` (valori a
  byte), `tecnint-ems-sau-mbs` (valore assoluto con segno).

### Mappe di verifica (`<nome>-check`)
Una sola richiesta documentata (di norma ≤ 22 registri, sempre entro il limite del
dispositivo) con identità o stato e una misura viva: serve al collaudo della comunicazione,
non alla telemetria. `huawei-sun2000-check` vale per le tre mappe SUN2000,
`zucchetti-zcs-hybrid-check` per le due ibride ZCS, `sunspec-common-check` (`SunS` a 40000 e
modello Common) per qualsiasi dispositivo SunSpec. Non sono ancora state lette da un dispositivo.

### Tolte dal pacchetto (`status: draft`, file conservati)
Mappe vuote o prive di senso: nessun documento e nessun decoder, né nel pacchetto né lato
server, oppure duplicato errato.

| Mappa | Motivo |
|---|---|
| `contrel-emm-pv` | deprecata, duplicato errato di `contrel-emm` (metà valori, registri inesistenti) |
| `contrel-emu-8di` | nessun documento Contrel, nessun decoder |
| `huawei-sunspec` | SunSpec non documentato sui SUN2000, nessun decoder; usare `sunspec-common-check` |
| `zucchetti-zcs-sunspec` | funzione 4 contraria a SunSpec e al documento ZCS, nessun decoder |
| `sunguard-sensor`, `sunguard-stringbox` | nessun documento, contenuto dei registri ignoto |

Un datalogger configurato con una di queste mappe non la trova nel nuovo pacchetto:
verificare le configurazioni prima di aggiornare. `solis-hybrid` resta `draft` (offset
confermati da Ver3.5, ma campi del contatore e storici non documentati).

### Principali problemi trovati
- `huawei-default`: metà dei blocchi segue la mappa SUN2000 legacy senza documento pubblico;
  `32153:10` divide un valore a 32 bit; mancano energia totale (32106) e giornaliera (32114).
- `abb-pro33`: è la mappa «Data I/O» di fabbrica del PRO-33.0-TL (documento FIMER): l'energia
  totale 46–47 è letta a metà (serve `38:10`).
- `solaredge-sunspec` e `abb-pvsxxx`: energia `WH` letta a metà e stato `St` non letto.
- `fronius-dm`: funziona solo con il profilo int+SF impostato sul Datamanager; URL del
  documento corretto (Datamanager, non GEN24).
- `sma-sunspec`: base 40001 e catena dei modelli confermate da SMA; l'indirizzo assoluto del
  modello 103 (40185) è dedotto: lo conferma `sma-sunspec-check`.
- `kostal-piko`: `172:6` e `258:24` leggono registri non documentati e tralasciano potenza
  apparente e tensione DC3; float con parola alta prima (da collaudare).
- `sofar-default`: è il protocollo degli inverter ad accumulo ME3000-SP / HYD-ES, non dei KTL.
- `zucchetti-zcs-hybrid`: il decoder PVPortal ha tre errori (frequenza, potenza stringa 2,
  seriale); `zucchetti-zcs-hybrid-v3` non legge `1156:7`, usato dal decoder.
- `sunaway-tgxx`: è il Santerno Sunway TG; temperatura in decimi (PVPortal usa centesimi).
- `seneca-z4ai`: non è un gateway ma un modulo a 4 ingressi analogici; `0:40` legge offset
  non documentati.
- `sunmeter-default`: temperatura in formato 14.2 (fattore 0,25; PVPortal usa 0,01).
- Kernel, Astrid, TEM: i decoder PVPortal usano registri non letti dalle mappe.
- CTT-4/8: temperature istantanee con offset +25; EMU-2it: campi Ah rinominati
  (`ah_rms`, `ah_dc`, `ah_ac`).

### Dettaglio per mappa
Esito del confronto: confermata, parziale, discrepanze, nessun documento. Decoder = numero
di campi. Dettagli, blocco per blocco, nelle `notes` e nei `doubts` di ogni file.

| Mappa | Esito | Verifica | Decoder | Check |
|---|---|---|---|---|
| `abb-pro33` | parziale | documento | 12 | `abb-pro33-check` |
| `abb-pvsxxx` | nessun documento | non verificato | 13 (PVPortal) | `sunspec-common-check` |
| `aros-default` | parziale | documento | 24 | `aros-default-check` |
| `astrid-array` | nessun documento | non verificato | 33 (PVPortal) | — |
| `astrid-copernico` | nessun documento | non verificato | 5 (PVPortal) | — |
| `contrel-ctt4` | confermata | documento | 14 | `contrel-ctt4-check` |
| `contrel-ctt8` | confermata | documento | 26 | `contrel-ctt8-check` |
| `contrel-elr-1ch` | confermata | documento | 6 | `contrel-elr-1ch-check` |
| `contrel-elr-4c` | confermata | documento | 9 | `contrel-elr-4c-check` |
| `contrel-elr-52as` | confermata | documento | 6 | `contrel-elr-52as-check` |
| `contrel-elr-d2v` | confermata | documento | 5 | `contrel-elr-d2v-check` |
| `contrel-ema-n` | confermata | documento | 34 | — |
| `contrel-ema` | discrepanze | documento | 27 | `contrel-ema-check` |
| `contrel-emc` | discrepanze | documento | 41 | `contrel-emc-check` |
| `contrel-eml-16` | discrepanze | documento | 20 | `contrel-eml-16-check` |
| `contrel-emm-4l-96` | confermata | documento | 50 | `contrel-emm-4l-96-check` |
| `contrel-emm-4l` | confermata | documento | 25 | `contrel-emm-4l-check` |
| `contrel-emm-dc` | confermata | documento | 16 | `contrel-emm-dc-check` |
| `contrel-emm-h-m` | confermata | documento | 45 | `contrel-emm-h-m-check` |
| `contrel-emm-pv` *(draft)* | discrepanze | non verificato | — | — |
| `contrel-emm-simplified` | parziale | dispositivo | 8 | `contrel-emm-simplified-check` |
| `contrel-emm` | confermata | documento | 43 | `contrel-emm-check` |
| `contrel-ems-96-pulse` | discrepanze | documento | 4 | `contrel-ems-96-pulse-check` |
| `contrel-ems-d3` | confermata | documento | 21 | `contrel-ems-d3-check` |
| `contrel-ems` | parziale | documento | 34 | `contrel-ems-check` |
| `contrel-emt-1c` | confermata | documento | 11 | `contrel-emt-1c-check` |
| `contrel-emu-2it` | confermata | documento | 13 | `contrel-emu-2it-check` |
| `contrel-emu-3ea` | confermata | documento | 31 | `contrel-emu-3ea-check` |
| `contrel-emu-8di` *(draft)* | nessun documento | non verificato | — | — |
| `contrel-hri-r40` | confermata | documento | 6 | `contrel-hri-r40-check` |
| `contrel-ri-sm` | discrepanze | documento | 5 | `contrel-ri-sm-check` |
| `contrel-ttc-v-485` | confermata | documento | 5 | `contrel-ttc-v-485-check` |
| `eteco-ema` | discrepanze | documento | 27 | `eteco-ema-check` |
| `elsist-slimline` | nessun documento | non verificato | 2 (PVPortal) | — |
| `energyteam-gsl` | nessun documento | non verificato | 4 (PVPortal) | — |
| `friem-recon-alt` | nessun documento | non verificato | 36 (PVPortal) | — |
| `fronius-dm` | parziale | documento | 9 (PVPortal) | `fronius-dm-check` |
| `goodwe-gw30k-mt` | nessun documento | documento | 24 | — |
| `huawei-default-2023` | confermata | documento | 27 | `huawei-sun2000-check` |
| `huawei-default` | discrepanze | non verificato | 29 | — |
| `huawei-dtsu666-h` | nessun documento | non verificato | 12 (PVPortal) | — |
| `huawei-minimal-2023` | confermata | documento | 15 | — |
| `huawei-sunspec` *(draft)* | nessun documento | non verificato | — | — |
| `ingburo-sirs485` | confermata | documento | 4 | — |
| `ingecon-sunxxtl` | nessun documento | non verificato | 5 (PVPortal) | — |
| `ingeteam-sunpower` | nessun documento | non verificato | 8 (PVPortal) | — |
| `ingeteam-sunstring` | nessun documento | non verificato | — | — |
| `kernel-st1` | nessun documento | non verificato | 18 (PVPortal) | — |
| `kernel-st21625` | nessun documento | non verificato | 17 (PVPortal) | — |
| `kostal-piko` | parziale | documento | 12 | `kostal-piko-check` |
| `omron-default` | nessun documento | non verificato | 10 (PVPortal) | — |
| `seneca-s604` | confermata | documento | 16 | `seneca-s604-check` |
| `seneca-z4ai` | parziale | documento | 9 | `seneca-z4ai-check` |
| `setecna-mbotg` | parziale | non verificato | — | — |
| `siel-csp-12` | nessun documento | non verificato | 9 (PVPortal) | — |
| `siel-dsp-soleil` | nessun documento | non verificato | 8 (PVPortal) | — |
| `sma-sunspec` | parziale | non verificato | 23 | `sma-sunspec-check` |
| `socomec-countis` | parziale | documento | 15 | — |
| `socomec-default` | nessun documento | non verificato | 6 (PVPortal) | — |
| `sofar-default` | parziale | documento | 8 | `sofar-default-check` |
| `solaredge-sunspec` | discrepanze | documento | 12 (PVPortal) | `solaredge-sunspec-check` |
| `solarlog-modbus` | discrepanze | documento | 17 | `solarlog-modbus-check` |
| `solax-x3` | nessun documento | non verificato | 150 | — |
| `solis-default` | parziale | dispositivo | 35 | `solis-default-check` |
| `solis-hybrid` *(draft)* | discrepanze | non verificato | 42 | `solis-hybrid-check` |
| `sunaway-tgxx` | parziale | documento | 11 | `sunaway-tgxx-check` |
| `sungrow-default` | confermata | documento | 59 | `sungrow-default-check` |
| `sunguard-sensor` *(draft)* | nessun documento | non verificato | — | — |
| `sunguard-stringbox` *(draft)* | nessun documento | non verificato | — | — |
| `sunmeter-default` | confermata | documento | 6 | — |
| `sztyft-md02` | confermata | documento | 2 | — |
| `sztyft-sht20` | confermata | documento | 2 | — |
| `tecnint-ems-sau-mbs` | nessun documento | non verificato | — | — |
| `tem-sb-16` | nessun documento | non verificato | 37 (PVPortal) | — |
| `weidmuller-stringbox-16` | discrepanze | non verificato | 23 | `weidmuller-stringbox-16-check` |
| `weidmuller-stringbox` | discrepanze | non verificato | 42 (PVPortal) | `weidmuller-stringbox-check` |
| `xantrex-default` | nessun documento | non verificato | 13 (PVPortal) | — |
| `zucchetti-zcs-0140` | nessun documento | non verificato | 16 (PVPortal) | — |
| `zucchetti-zcs-hybrid-v3` | parziale | documento | 12 | — |
| `zucchetti-zcs-hybrid` | parziale | documento | 12 | `zucchetti-zcs-hybrid-check` |
| `zucchetti-zcs-sunspec` *(draft)* | nessun documento | non verificato | — | — |

### Prossimi passi proposti
1. Collaudare le mappe `-check` sui dispositivi disponibili, poi le funzioni documentate
   (Weidmüller, Solar-Log) e i blocchi corretti (EMA, EMS-96 pulse).
2. Formato v2, insieme all'adeguamento dei driver: dimensione massima della richiesta,
   fattori SunSpec dinamici, bit di allarme, soglie di validità, offset; eventualmente decoder
   in file separati dalla lista dei registri (`decoders/<family>/<name>.json`), riuniti da
   `tools/build.py` nel pacchetto.
3. Consumatori: con `class_name` valorizzato su più mappe, l'importazione PVPortal dei profili
   va adeguata (§6.10) prima di usare questi decoder lato server.

## 8. Un driver per modello e versione: unione con alias revocata (2026-12-16)

Le release `v2026.12.16.4` e `.5` avevano unito con `aliases` mappe di modelli o versioni
diverse. Regola definitiva: **modelli diversi e versioni diverse dello stesso apparecchio sono
driver distinti, mai alias**. Le mappe sono tornate allo stato precedente all'unione
(`contrel-ems`, `contrel-ema`, `eteco-ema`, `contrel-emm-pv`, `sztyft-sht20` e i check
`contrel-ems-check`, `contrel-ema-check`, `eteco-ema-check`, `contrel-emu-3ea-check`,
`contrel-ttc-v-485-check`); `contrel-ema-n-check` e `contrel-id-check` sono state tolte.
Nessuna mappa usa `aliases`.

Nuovo driver distinto `contrel-ema-im145`: EMA di **prima generazione** (IM145 v6.6, valori
interi a 4 registri da 1000h), finora decodificata solo dalle classi legacy `ContrelEma` (PV)
e `Contrel/EMA` (MS), che leggono esattamente quegli indirizzi. Diverso dalla serie N
(IM145.1, valori a 2 registri), cui corrispondono `contrel-ema-n`, `contrel-ems` e, per
indirizzi, anche le mappe PVLogger `contrel-ema` ed `eteco-ema` (titolo «EMA», generazione da
stabilire sul dispositivo).

Restano distinte anche le altre famiglie con più versioni: `huawei-default`/`-2023`/
`minimal-2023`, `zucchetti-zcs-hybrid`/`-v3`, `contrel-emm`/`contrel-emm-4l`/
`contrel-emm-simplified`, `contrel-ctt4`/`ctt8`, `siel-csp-12`/`siel-dsp-soleil`.

## 9. Formato 2: letture multiple e scritture (2026-12-16)

I sorgenti hanno tre sezioni operative nello stesso file: `reads` (una lettura per funzione
1–4), `decoder` (campi con `function` quando le letture sono più di una) e `writes` (punti
scrivibili con funzione 5, 6 o 16, tipo, scala, limiti, codici ammessi e persistenza). Ogni
release pubblica due pacchetti: v1 (`manifest.json`/`catalog.json`, formato originale, senza
scritture, identico byte per byte a quello precedente alla migrazione) e v2
(`manifest-v2.json`/`catalog-v2.json`, completo). I consumatori passano al v2 nei rispettivi
repository.

Scritture estratte solo dai documenti pubblici dei costruttori già collegati alle mappe
(pagina o registro nella `description`, deduzioni nei `doubts` con prefisso «[scritture]»):
contatori e sensori (Seneca S604 e Z4-AI, Socomec Countis, Sunmeter, XY-MD02, Weidmüller
16i+), Huawei (Issue 02 e Issue 05 separati per versione), Fronius Datamanager (modello
SunSpec 123), ABB PRO-33, Sungrow, Solis (grid e hybrid), Kostal Piko, AROS NetMan,
Santerno/Sunaway, Zucchetti ZCS hybrid. Escluse: firmware, password, ripristino di fabbrica,
rete IP, calibrazioni, soglie di protezione di rete, curve e programmazioni orarie; escluso
anche l'indirizzo SunSpec (modello 1) di SolarEdge e ABB PVS, non confermato dai costruttori.
Le mappe senza documento o con documenti di sola lettura non hanno scritture (motivo nelle
note). Contrel: vedi §10.

## 10. Vocabolario comune dei campi (2026-12-16)

Prima: 1665 campi con 784 nomi diversi per le stesse grandezze (`Pac`, `active_power`,
`power_ac`, `system_active_power`…), `output` presente solo su metà dei campi e scale miste
(W/kW, Wh/kWh). Ora `config/fields.json` (172 nomi e 19 schemi, allineati ai nomi standard di
IOTGate) è il riferimento e `build.py` lo impone. Rinomina: 1062 campi portati al nome canonico,
275 già canonici, 276 campi propri dei costruttori con prefisso `x_`, 52 letture duplicate
rimosse (stringbox in stile PVPortal che ripetevano per ogni stringa la stessa tensione o
temperatura). Scale riportate all'unità canonica con `factor` (registri invariati); `output`
eliminato. Casi particolari: gli inverter virtuali di `friem-recon-alt` (0–5) diventano
`_unit_1`…`_unit_6`; i due contatori di `elsist-slimline` `_unit_1`/`_unit_2`; gli ingressi di
Seneca Z4-AI sono analogici (`analog_input_<n>`); `Eac` di `xantrex-default` resta `x_eac`
(periodo non documentato, distinto dal totale).

Scritture Contrel aggiunte (1003 su 25 mappe, solo dai documenti Contrel); escluse quelle di
`contrel-ema` ed `eteco-ema`, finché la generazione dell'apparecchio non è accertata.

## 11. Vocabolario delle scritture (2026-12-16)

`config/fields.json` contiene anche `writes` (98 nomi) e `write_patterns` (6 schemi) per
setpoint, comandi e configurazione; `build.py` li impone come per i campi. Su 1320 scritture
dei sorgenti: 206 rinominate, 134 già canoniche, 980 proprie dei costruttori con prefisso `x_`
(soglie e bande per canale, contatori a impulsi, uscite programmabili, display e LED, codici di
setup). Scale portate all'unità canonica con `factor`, `min` e `max` (kW → W, min e ms → s).
Restano `x_`, per prudenza: rapporti TA/TV Contrel con unità non documentata, ritardi di
risposta senza unità, e il secondo registro quando un apparecchio offre due registri per la
stessa grandezza (per esempio Huawei limite in kW e in W).

Aggiornamento: aggiunte al vocabolario le famiglie di scrittura più comuni (120 nomi e 54
schemi in tutto): configurazione di uscite e ingressi digitali (`digital_output_<n>_mode`,
`_delay`, `_pulse_weight`…, `digital_input_<n>_mode`, `_contact_type`…), soglie programmabili
(`setpoint_<n>_…`), allarmi (`alarm_<n>_…`), contatori (`counter_<n>_…`), soglie per sonda
(`temperature_trip_threshold_<n>`, `current_leakage_trip_threshold_<n>`), peso e durata
dell'impulso, formato dati, ventilazione, display, curva Q(U) e timeout del controllo remoto.
560 scritture `x_` portate al nome canonico (ms, min e mA convertiti); restano `x_` 420
scritture realmente specifiche o con unità non documentata.

Set inglese: `config/fields.en.json`, file separato dall'italiano (nessuna voce bilingue),
con gli stessi nomi, unità e ordine; tradotte descrizioni, classi e regole. `build.py --check`
verifica l'allineamento dei due set; asset di release `fields.en.json`.
File rinominati: `config/fields_it.json` (italiano, `"language": "it"`) e `config/fields_en.json`
(inglese); asset di release con gli stessi nomi.

Confronto con i nomi standard di IOTGate (16 dicembre 2026): `battery_voltage` e
`battery_current` → `voltage_battery` e `current_battery` (prima la grandezza; unica mappa:
solis-hybrid); aggiunti `power_battery_charge` e `power_battery_discharge` (non negativi);
descrizioni e regola che distinguono `energy_active_import/export` (contatore al proprio punto
di misura) da `energy_grid_import/export` (punto di scambio visto da inverter o accumulo);
regola sull'unità solo fisica (null per testi, codici e stati; istanti in secondi epoch Unix).
`cos_phi` resta distinto da `power_factor` (sfasamento contro fattore di potenza vero).

## 12. Higeco GWC: primo decoder a layout (16 dicembre 2026)

Nuova mappa `higeco-gwc` (`higeco/gwc`), unione anonimizzata dei due export della mappa Modbus
del gateway (firmware 26.9.28): N inverter (profilo A, 23 grandezze, 46 registri; profilo B, 43
grandezze, 86 registri), protezione di interfaccia (10 grandezze) e contatore (62 grandezze),
float a 2 registri con word alta per prima. Il formato 2 ammette ora `decoder.layout` e
`decoder.blocks` (regs relativi al blocco, firma del blocco di ancoraggio), validati da
`build.py`; la mappa è solo nel pacchetto v2. Regola di riconoscimento come nel decoder condiviso
di NoWireOS-U. Dubbi nella provenance: unità di M005, ore di funzionamento, gradi indicati °C.

## 13. Marcatore esplicito delle mappe di verifica (16 dicembre 2026)

Su richiesta di NoWireOS-U, le 45 mappe di check rapido hanno `"role": "check"` (solo nel
pacchetto v2; il v1 non cambia). `build.py` verifica che ogni mappa indicata da `check` abbia il
ruolo e che ogni mappa con il ruolo sia indicata da almeno una mappa, anche in bozza (per esempio
solis-hybrid-check, indicata da solis-hybrid).

## 14. Differenze dal confronto con la produzione IOTGate (16 dicembre 2026)

Verificate sui documenti dei costruttori, non copiate dalla produzione:
- Contrel EMC, EMM, EMM-h/m, EMS-D3: fattore di potenza e cosφ ±1000 (fattore 0,001, come EMS
  IM145.1 per gli stessi registri); potenze attive e reattive lette con segno (slong).
- Temperature con segno in tutte le mappe (14 campi; SunSpec: int16 con 0x8000 non implementato).
- Sunway TG: temperatura IGBT a 0,01 °C (M064 ±32000 = ±320,0 °C); aggiunto M002 fattore di potenza.
- ABB PRO-33: frequenza al registro 5 (il 7 è la potenza); aggiunti potenza apparente, reattiva,
  CosPhi ed energia totale dai Data I/O di fabbrica.
- Solis (solis-default): la mappa coincide con il documento (3004 potenza, 3041 temperatura,
  3042 frequenza); la produzione IOTGate è spostata di +1 su tutta la mappa.
- Le altre differenze di fattore erano solo di unità (produzione in kW/kWh, mappe in W/Wh).

## 15. Campi mancanti delle mappe attive (16 dicembre 2026)

Dal confronto con la produzione IOTGate, verificati campo per campo sui documenti dei costruttori
(i campi non documentati restano esclusi e sono elencati nei dubbi delle mappe):
- Huawei default e default-2023 (Issue 02 e Issue 05): +60 campi ciascuna (identità 30070-30082,
  stringhe PV 9-24, misure AC 32066-32094, stato, energie); i «PVn» 1-8 sono stringhe, non MPPT.
  I segnali presenti solo nel protocollo V3.0 restano fuori (eventuale mappa distinta).
- Contrel CTT-4/CTT-8: massime, soglie di allarme e di sgancio, ventole (x_); Contrel EMA: fattore
  di potenza, cosφ, potenze (IM145.1, generazione da confermare); Eteco EMA: +38 campi.
- Solis (default): potenza reattiva e apparente, fattore di potenza, parole di errore; Sungrow: +11
  campi; Ingburo SIRS485: seconda temperatura; ABB PVS e SolarEdge (modello 103): energia a 32 bit,
  potenze con segno.

## 16. SMA SunSpec dalla specifica (16 dicembre 2026)

`sma-sunspec` generata dalle definizioni JSON ufficiali SunSpec (modelli 1, 103, 120, 121, 122,
123, 160 modulo 1): 166 campi, fattori di scala come campi `*_sf`. Indirizzi dalla catena dei
modelli supportati elencati da SMA e dalle lunghezze fisse (1, 11, 12 portano il 103 a 40185,
confermato dalla produzione); da 40237 in poi da confermare sul dispositivo. La catena della
produzione IOTGate (101, 102, 103 consecutivi, serie 700) non è quella di un dispositivo.

## 17. Mappe mancanti attive (16 dicembre 2026)

- Contrel EMU-3ea (505 campi) ed EMU-2it (27) completate dai protocolli IM192 e IM186: le mappe
  di produzione «qen-emu-*» sono gli stessi dispositivi (stessi indirizzi). EMU-3ea legge circa
  1000 registri per ciclo (un terzo per il registro eventi). La produzione EMU-2it è spostata
  di 2 registri rispetto al documento.
- Nuova `circutor-cvm-e3-mini`: la mappa di produzione «contrel-cvm-e3-pv» è un Circutor
  CVM-E3-MINI (manuale M170B01-03, cap. 7.3), 94 campi, funzione 4, blocchi ≤ 40 registri.
- SMA SunSpec: un inverter reale espone la catena 1 → 103 a 40070 senza i modelli 11/12.
  `sma-sunspec` segue il dispositivo (verificata); la catena dedotta con 11/12 (103 a 40185,
  120-160) è la mappa distinta `sma-sunspec-net`, in bozza. La mappa di verifica passa a 40070.
- contrel-emm-pv resta in bozza (probabile EMM-h-M: usare contrel-emm-h-m); «qen-qe» senza
  costruttore né documento: non pubblicabile.

## 18. Correzioni del 17 dicembre 2026

Seguito dell'[audit iniziale](AUDIT-2026-12-17.md). Il catalogo conta 78 mappe operative,
76 verifiche rapide e 8 bozze. Tutte le mappe operative indicano un check. Il v2 contiene
154 mappe e 1280 scritture, il v1 ne contiene 153 senza scritture. Il decoder a layout di
Higeco rimane esclusivo del v2. Il suo check legge soltanto due parole grezze. Anche
i check di Ingeteam Sunstring, Setecna e Tecnint verificano solo la comunicazione.

### Compatibilità e collaudo

- **Fronius Datamanager.** Il vecchio decoder float sotto il nome `fronius-dm` è stato
  sostituito dal profilo int+SF dichiarato. Prima di aggiornare controllare a 40069
  ID e lunghezza. Con 111–113 e lunghezza 60 selezionare `fronius-dm-float`, solo lettura.
  Con 101–103 e lunghezza 50 usare `fronius-dm`. Per i comandi verificare anche 123 e 24
  a 40227–40228 e le scale dinamiche a 40250–40252. L'applicazione deve interpretarle
  e verificare il profilo prima di scrivere. Il catalogo non può imporlo sul dispositivo.
  Verificati hash, offset e dimensioni delle definizioni SunSpec
  [103](https://raw.githubusercontent.com/sunspec/models/master/json/model_103.json),
  [113](https://raw.githubusercontent.com/sunspec/models/master/json/model_113.json) e
  [123](https://raw.githubusercontent.com/sunspec/models/master/json/model_123.json)
  con le basi del [manuale Datamanager](https://manuals.fronius.com/html/4204102049/en-US.html).
- **Seneca S604.** Le opzioni di `demand_period` ora sono espresse in secondi.
  Nel [manuale MI00394-3-EN](https://www.seneca.it/media/3675/mi00394-3-en.pdf),
  indirizzo esadecimale 2040, i codici corrispondono a 5, 10, 15, 30, 45 e 60 minuti.
  Gli ultimi due non sono disponibili con finestra mobile. Per Kostal Piko i limiti
  del delta cos φ corrispondono esattamente a ±26214 passi.
- **Solar-Log e Weidmüller.** Letture passate da FC03 a FC04. Provare la richiesta
  su ciascun firmware prima di aggiornare. Le medie Transclinic sono campi distinti
  dai valori istantanei legacy da confermare. Il MODEL_ID del 16i+ è `device_model_code`.
  Riferimenti nelle rispettive mappe, tabella compact e allegati Modbus Transclinic.
- **TEM SB-16.** Restano 16 correnti. Le parole 32 e 33 sono disponibili grezze in
  attesa di identificare temperatura, tensione o ulteriori canali.
- **ZCS 0140.** Rimosso il duplicato MPPT2 a 12. Il registro 11 rimane grezzo.
  Le tensioni PV usano 0,1 V e la frequenza a 14 usa 0,01 Hz, secondo le integrazioni
  secondarie citate in provenance. Manca la conferma del costruttore per la variante.
  ZCS Hybrid V3 ha un proprio check a 1412–1417.
- **Solis, ABB, Contrel e Huawei.** Allineati la scala del fattore di potenza Solis
  (0,001, da confermare per l'ambiguità documentale), il tipo senza segno della potenza
  apparente ABB, l'unità percentuale THD, i nomi dei campi di verifica e le varianti
  equivalenti dei tipi interi. Per Astrid Array rimossa la sovrapposizione a 221–223.
- **Blocchi grezzi.** Conservata la copertura dei blocchi legacy senza decoder.
  Ora le condivisioni e i blocchi grezzi dei decoder statici sono dichiarati e
  verificati. La mancanza di `persistent` non permette di dedurre la persistenza.

Le prove automatiche verificano i dati e i pacchetti locali. Nessun comando inviato
ai dispositivi. Le 25 mappe operative classificate «non verificato» mantengono tale
stato. Un check derivato da una mappa non certifica l'apparato.

Con i sorgenti di `a82985c` il generatore aggiornato riproduce lo SHA-256 v1 iniziale
`19335c3e6361452b576cdb72cee602b5ed17b0b7499cb2746737353d96012d0c`.
Le modifiche ai dati producono le versioni locali `29b78d4bcb5cc36a` (v1) e
`19aa7e8e961f958d` (v2).

## 19. Mapping delle variabili da documentazione pubblica (17 dicembre 2026)

Confronto con `14deacd`. Aggiunti 82 campi di telemetria ai blocchi esistenti e 138 in un profilo Huawei distinto. Il conteggio esclude le copie dei quattro stati nel check Setecna. Ogni nuovo campo segue il vocabolario comune, ampliato con 30 voci o schemi in ciascuna lingua. Nessuna nuova scrittura e nessuna variazione delle richieste delle mappe esistenti.

| Mappa | Campi aggiunti | Riscontro |
|---|---:|---|
| [Setecna MB-OTG](maps/setecna/setecna-mbotg.json) | 4 | Manuale r02 p. 8, bobine FC01 0–3. Allarme, riscaldamento, sanitario e fiamma. Il formato 1 continua a esporre la sola lettura. |
| [Seneca S604](maps/seneca/seneca-s604.json) | 26 | MI00394-3-EN. Completate le 128 parole lette, inclusi saldi e contatori. Import ed export attivi passano da int64 a uint64. Confermare i saldi negativi e i contatori opzionali sul modello effettivo. |
| [Contrel EMM-4L](maps/contrel/contrel-emm-4l.json) | 23 | IM457-IU p. 5. Medie, potenze, sbilanciamenti, energie, ore di marcia e THD. Restano grezzi 355–357 e 405–406 per incertezza sulla scala. |
| [Contrel EMM semplificato](maps/contrel/contrel-emm-simplified.json) | 15 | IM150 v0.95. Campi completi per le parole disponibili. Escluse le mezze misure a 4133 e 4142 e il blocco 4174–4185 del diverso profilo IM160. Verificare la modalità tariffaria. |
| [Socomec COUNTIS](maps/socomec/socomec-countis.json) | 14 | Misure di fase e contatori parziali positivi condivisi dalle tabelle C550 e C650 consultate. Il nome generico non identifica una variante. La presenza dei blocchi e la direzione dell'energia richiedono conferma. |
| [Huawei SUN2000 V3.0](maps/huawei/huawei-sun2000-modbus-v3-0-i01-doc-2023-01-17.json) | 138 | Issue 01, cap. 3. Nuovo profilo trifase in sola lettura con MPPT, stati di stringa, allarmi e statistiche. Le 196 parole sono associate a campi. Verificare firmware, ingressi e disponibilità dei blocchi. |

I riferimenti si trovano nella provenance delle mappe. Le fonti Huawei V3.0 e Contrel IM150 sono state ricontrollate per SHA-256. Per le tabelle HTML COUNTIS la consultazione non ha fornito un file originale da verificare per hash. La V3.0 non identifica il protocollo di `huawei-default`. In particolare il dato a 32162 richiede anche 32163 e il registro 32269 non è elencato nella tabella V3.0.

Nessuna tabella pubblica sufficientemente precisa per completare Tecnint EMS-SAU-MBS e Ingeteam SunString, entrambi ancora privi di decoder. Restano da identificare anche i registri grezzi Astrid, Ingeteam SunPower, Omron e TEM, il profilo applicativo del PLC Elsist e la variante ZCS 0140. Le verifiche sui documenti e sui cataloghi locali non sostituiscono il collaudo con valori reali.

## 20. Profili Huawei e compatibilità

La data dopo `doc` è quella della specifica Modbus. La versione installata va verificata sul dispositivo. Quando la tabella riguarda più firmware il nome riporta la revisione del documento. Le fonti sono in `provenance` nei file collegati.

| Profilo principale | Alias precedente |
|---|---|
| [huawei-sun2000-modbus-i02-doc-2021-08-12](maps/huawei/huawei-sun2000-modbus-i02-doc-2021-08-12.json) | `huawei-default` |
| [huawei-sun2000-modbus-i05-doc-2023-02-16](maps/huawei/huawei-sun2000-modbus-i05-doc-2023-02-16.json) | `huawei-default-2023` |
| [huawei-sun2000-modbus-i05-doc-2023-02-16-minimal](maps/huawei/huawei-sun2000-modbus-i05-doc-2023-02-16-minimal.json) | `huawei-minimal-2023` |
| [huawei-sun2000-modbus-v3-0-i01-doc-2023-01-17](maps/huawei/huawei-sun2000-modbus-v3-0-i01-doc-2023-01-17.json) | `huawei-sun2000-v3` |
| [huawei-sun2000-v200r002-doc-2017-04-27](maps/huawei/huawei-sun2000-v200r002-doc-2017-04-27.json) | Nuovo, sola lettura |
| [huawei-sun2000mb-v200r023c10-doc-2024-02-01](maps/huawei/huawei-sun2000mb-v200r023c10-doc-2024-02-01.json) | Nuovo, sola lettura |

I profili completi Issue 02 e Issue 05 coincidono per tutti gli 87 campi decodificati comuni. Issue 02 legge anche seriale e codice prodotto. Issue 05 comprende due scritture aggiuntive a 42405 e 45086. Nessuna scrittura preesistente è cambiata rispetto a `62a3178`.

La tabella del 2017 usa 32290 per la potenza attiva, le successive usano 32080. A 32262 e 32306 la tabella del 2017 espone tensione PV1 ed energia totale, la V3.0 espone un allarme e lo stato della stringa 7. Anche una famiglia firmware presente in più manuali non garantisce da sola la compatibilità. Tenere separato il controllo storico. Dal profilo 2021 sono stati tolti sette blocchi grezzi privi di decoder e non giustificati dalla relativa tabella. Verificare eventuali usi delle parole grezze.

Gli alias riguardano solo i nomi delle mappe. Nei profili completi 2021 e 2023 le tensioni e correnti PV1–PV8 usano ora `dc_string` al posto di `dc_mppt`. Il codice prodotto a 30025 usa `device_part_number`, il modello a 30070 usa `device_model_code` e il conteggio a 30071 usa `pv_string_count`. Nel profilo minimo 37119 indica energia immessa (`energy_grid_export_total`) e 37121 energia prelevata (`energy_grid_import_total`). Prima della distribuzione controllare le associazioni delle serie storiche e il verso del contatore.

Simulazione locale di aggiornamento v2 con NoWireOS-U Linux (`6a9d3b8`) dal catalogo di `62a3178`. I quattro nomi nuovi vengono caricati. I primi tre alias della tabella selezionano invece le definizioni incorporate e il quarto resta irrisolto. Su ESP il codice può conservare come orfana una copia già configurata. Fieldbus-Toolkit (`449dc46`) gestisce gli alias. Verificare la risoluzione dei nomi nelle versioni distribuite e provare la migrazione delle configurazioni prima del rilascio. Nessun test su dispositivi fisici.
