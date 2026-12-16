# Modbus-Maps

- Repository **pubblico**: fonte unica delle mappe Modbus per IOTGate, NoWireOS-U,
  Fieldbus-Toolkit e, in seguito, PVPortal. Le applicazioni scaricano le release
  anonimamente (asset `manifest.json` e `catalog.json`).
- Nessun nome di impianto, cliente o persona, indirizzo IP, host, seriale di impianto,
  riferimento commerciale, credenziale, URL di repository privati o PDF dei costruttori in
  nessun file né nella cronologia. L'elenco privato dei nomi vietati sta fuori dal
  repository (`~/.config/modbus-maps/private-words.txt` o `MODBUS_MAPS_PRIVATE_WORDS`).
- Una mappa per file in `maps/<family>/<name>.json`, con `provenance`. Solo chiavi ammesse
  nel pacchetto (vedi README). I decoder a layout (`decoder.layout`/`blocks`) vanno solo nel pacchetto v2 (README).
- Prima di ogni commit: `python3 -I tools/test_build.py` e `python3 -I tools/build.py --check`.
  Per una release: `python3 -I tools/build.py --release`, tag `vAAAA.MM.GG[.N]`, asset
  `dist/manifest.json`, `dist/catalog.json` (formato 1) e `dist/manifest-v2.json`,
  `dist/catalog-v2.json` (formato 2: `reads`, `decoder`, `writes`). Il v1 non deve cambiare per
  effetto del solo formato: confrontarne lo SHA-256 quando si tocca `tools/build.py`.
  Più i vocabolari `config/fields_it.json` (italiano) e `config/fields_en.json` (inglese).
- Tenere sempre separate le cose: una lingua per file (mai voci bilingui), una mappa per
  modello/versione, scritture e letture in sezioni distinte.
- Non modificare da qui i progetti consumatori: i loro adeguamenti si fanno nei rispettivi
  repository. PVPortal è in produzione: nessun intervento senza richiesta esplicita.
