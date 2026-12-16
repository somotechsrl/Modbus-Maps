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
