#!/usr/bin/env python3
"""Validate the Modbus maps and build the release bundle.

    python3 tools/build.py                 # valida e scrive dist/catalog.json e dist/manifest.json
    python3 tools/build.py --check         # valida soltanto
    python3 tools/build.py --format        # riscrive le mappe nel formato canonico

The repository and its releases are public: every file of the repository is scanned
for forbidden content (``config/forbidden-patterns.txt``: addresses, e-mails, private
repositories) and for the private word list of plant/customer names, kept OUTSIDE the
repository (``MODBUS_MAPS_PRIVATE_WORDS`` or ``~/.config/modbus-maps/private-words.txt``).

The bundle has exactly the format of NoWireOS-U ``shared/drivers/export_modbus_bundle.py``
(``{"schema_version":1,"maps":[...]}`` sorted by name, canonical compact JSON with a final
newline) and is read by NoWireOS-U (via IOTGate ``modbus_catalog.py``) and Fieldbus-Toolkit.
Only standard library.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / 'maps'
DIST = ROOT / 'dist'
FORBIDDEN_PATTERNS = ROOT / 'config/forbidden-patterns.txt'
PRIVATE_WORDS_VARIABLE = 'MODBUS_MAPS_PRIVATE_WORDS'
SCAN_SKIP_DIRS = {'.git', 'dist', '__pycache__'}
SCAN_SUFFIXES = {'.json', '.md', '.py', '.txt', '.yml', '.yaml', '.toml', '.cfg', '.sh', ''}

SCHEMA_VERSION = 1
PACKAGE_KEYS = ('name', 'directory', 'family', 'firm', 'model', 'description', 'modbus', 'status')
# Optional link from a full map to its quick-check map (published as well) and former
# names of the same definition (aliases), so that one map has one definition only.
OPTIONAL_KEYS = ('check', 'aliases')
# Generated in the bundle only: compatibility entry of an alias -> canonical name.
ALIAS_OF = 'alias_of'
MAP_KEYS = set(PACKAGE_KEYS) | set(OPTIONAL_KEYS) | {'provenance'}
MODBUS_KEYS = {'function', 'registers', 'source', 'extent', 'decoder'}
DECODER_KEYS = {'kind', 'class_name', 'model', 'rated_power_w', 'fields'}
FIELD_KEYS = {'name', 'regs', 'output', 'type', 'factor', 'unit'}
PROVENANCE_KEYS = {'sources', 'documents', 'verification', 'notes', 'doubts'}
SOURCE_KEYS = {'project', 'path', 'commit', 'url', 'sha256'}
DOCUMENT_KEYS = {'title', 'url', 'original_url', 'sha256'}
VERIFICATION = {'documento', 'simulatore', 'dispositivo', 'non verificato'}
# active/deprecated go in the bundle (every map of the bundle is executable on the
# dataloggers); draft maps stay in the repository only.
STATUS = {'active', 'deprecated', 'draft'}
PUBLISHED = {'active', 'deprecated'}
NAME = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')
SHA256 = re.compile(r'^[0-9a-f]{64}$')
COMMIT = re.compile(r'^[0-9a-f]{7,40}$')
# Value types with the semantics of IOTGate modbus_postprocessor (also Fieldbus-Toolkit):
# name -> number of 16-bit words (None: any length, strings).
TYPES = {
    'unsigned': 1, 'signed': 1,
    'ulong': 2, 'long': 2, 'slong': 2, 'ulong_cdab': 2, 'long_cdab': 2, 'slong_cdab': 2,
    'uint64': 4, 'int64': 4,
    'float_abcd': 2, 'float_badc': 2, 'float_cdab': 2, 'float_dcba': 2,
    'string': None,
}
MAX_REQUEST = 125


class MapError(ValueError):
    pass


def canonical(value: object) -> bytes:
    """Same serialization as NoWireOS-U export_modbus_bundle.canonical."""
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':')) + '\n').encode('utf-8')


def pretty(entry: dict) -> str:
    """Canonical source formatting: indented, one decoder field per line."""
    def dump(value, indent):
        pad, inner = '  ' * indent, '  ' * (indent + 1)
        if isinstance(value, dict) and value:
            items = [f'{inner}{json.dumps(key, ensure_ascii=False)}: {dump(item, indent + 1)}'
                     for key, item in value.items()]
            return '{\n' + ',\n'.join(items) + f'\n{pad}}}'
        if isinstance(value, list) and value and not all(isinstance(item, dict) and 'regs' in item for item in value):
            if all(not isinstance(item, (dict, list)) for item in value) and all(isinstance(i, int) for i in value):
                return json.dumps(value)
            return '[\n' + ',\n'.join(f'{inner}{dump(item, indent + 1)}' for item in value) + f'\n{pad}]'
        if isinstance(value, list) and value:  # decoder fields: one compact line each
            return '[\n' + ',\n'.join(f'{inner}' + json.dumps(item, ensure_ascii=False, separators=(', ', ': '))
                                      for item in value) + f'\n{pad}]'
        return json.dumps(value, ensure_ascii=False)
    return dump(entry, 0) + '\n'


def parse_registers(text: str) -> list[tuple[int, int]]:
    """``addr[:count]`` tokens separated by single spaces, decimal without leading zeros."""
    if not isinstance(text, str) or not text or len(text) > 4096 or text != ' '.join(text.split()):
        raise MapError('registers vuoto, troppo lungo o con spazi non canonici')
    result = []
    for token in text.split(' '):
        match = re.fullmatch(r'(0|[1-9][0-9]*)(?::([1-9][0-9]*))?', token)
        if not match:
            raise MapError(f'blocco registri non valido: {token!r}')
        first, count = int(match.group(1)), int(match.group(2) or 1)
        if first > 65535 or first + count > 65536:
            raise MapError(f'blocco registri fuori intervallo: {token}')
        result.append((first, count))
    return result


def _text(value, limit, what, required=True):
    if value is None and not required:
        return
    if not isinstance(value, str) or (required and not value) or len(value) > limit \
            or any(ord(char) < 32 for char in value):
        raise MapError(f'{what} non valido')


def _keys(value, allowed, what):
    if not isinstance(value, dict):
        raise MapError(f'{what}: oggetto atteso')
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise MapError(f'{what}: chiavi non ammesse {unknown}')


PRIVATE_PREFIX = r'(?<![0-9A-Za-z])'


def describe(pattern: re.Pattern) -> str:
    """Pattern shown in errors; a private word is never printed (CI logs are public)."""
    return "parola dell'elenco privato" if pattern.pattern.startswith(PRIVATE_PREFIX) else repr(pattern.pattern)


def private_words_path() -> Path:
    configured = os.environ.get(PRIVATE_WORDS_VARIABLE)
    return Path(configured) if configured else Path.home() / '.config/modbus-maps/private-words.txt'


def load_forbidden(patterns: Path = FORBIDDEN_PATTERNS, words: Path | None = None,
                   require_words: bool = False) -> list[re.Pattern]:
    """Generic regular expressions of the repository + private whole words (case-insensitive)."""
    def lines(path):
        return [line.strip() for line in path.read_text(encoding='utf-8').splitlines()
                if line.strip() and not line.lstrip().startswith('#')]
    result = [re.compile(line) for line in lines(patterns)]
    words = words or private_words_path()
    if words.is_file():
        result += [re.compile(PRIVATE_PREFIX + re.escape(word) + r'(?![0-9A-Za-z])', re.IGNORECASE)
                   for word in lines(words)]
    elif require_words:
        raise MapError(f'elenco privato delle parole vietate non trovato: {words} '
                       f'(variabile {PRIVATE_WORDS_VARIABLE})')
    return result


def scan_repository(root: Path, forbidden: list[re.Pattern]) -> list[str]:
    """Every text file of the repository (public): no forbidden pattern or private word."""
    errors = []
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if not path.is_file() or SCAN_SKIP_DIRS & set(relative.parts) or path.suffix not in SCAN_SUFFIXES \
                or relative == FORBIDDEN_PATTERNS.relative_to(ROOT):
            continue
        try:
            text = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            errors.append(f'{relative}: file non testuale nel repository')
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for pattern in forbidden:
                if pattern.search(line):
                    errors.append(f'{relative}:{number}: contenuto vietato ({describe(pattern)})')
    return errors


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def validate_map(entry: dict, blocked: list[re.Pattern], path: Path | None = None) -> None:
    _keys(entry, MAP_KEYS, 'mappa')
    missing = sorted(MAP_KEYS - set(OPTIONAL_KEYS) - set(entry))
    if missing:
        raise MapError(f'campi mancanti {missing}')
    name = entry['name']
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise MapError('nome non valido (minuscole, cifre e trattini, massimo 64)')
    for key in ('firm', 'model'):
        _text(entry[key], 120, key)
    for key in ('directory', 'family', 'description'):
        _text(entry[key], 500, key)
    if not NAME.fullmatch(entry['family']):
        raise MapError('family non valida')
    if path is not None and (path.parent.name != entry['family'] or path.stem != name):
        raise MapError(f'percorso atteso maps/{entry["family"]}/{name}.json')
    if entry['status'] not in STATUS:
        raise MapError(f'status non valido: {entry["status"]!r}')
    if 'check' in entry and (not isinstance(entry['check'], str) or not NAME.fullmatch(entry['check'])
                             or entry['check'] == name):
        raise MapError('check deve indicare il nome di un\'altra mappa')
    if 'aliases' in entry:
        aliases = entry['aliases']
        if not isinstance(aliases, list) or not aliases or len(set(map(str, aliases))) != len(aliases) \
                or not all(isinstance(alias, str) and NAME.fullmatch(alias) and alias != name for alias in aliases):
            raise MapError('aliases deve essere una lista di nomi diversi dal nome della mappa')

    modbus = entry['modbus']
    _keys(modbus, MODBUS_KEYS, 'modbus')
    function = modbus.get('function')
    if not isinstance(function, int) or isinstance(function, bool) or function not in (1, 2, 3, 4):
        raise MapError('function deve essere 1–4 (sola lettura)')
    windows = parse_registers(modbus.get('registers'))
    _text(modbus.get('source'), 500, 'source', required=False)
    if 'extent' in modbus and modbus['extent'] != 'auto':
        raise MapError('extent ammesso solo «auto»')
    if 'decoder' in modbus:
        decoder = modbus['decoder']
        _keys(decoder, DECODER_KEYS, 'decoder')
        for key in ('kind', 'class_name', 'model'):
            _text(decoder.get(key), 120, f'decoder.{key}', required=False)
        power = decoder.get('rated_power_w')
        if power is not None and (isinstance(power, bool) or not isinstance(power, (int, float))):
            raise MapError('decoder.rated_power_w non numerico')
        fields = decoder.get('fields')
        if not isinstance(fields, list) or not fields:
            raise MapError('decoder.fields vuoto')
        if function not in (3, 4):
            raise MapError('decoder ammesso solo con funzioni 3 e 4 (registri)')
        read = {address for first, count in windows for address in range(first, first + count)}
        names = set()
        for field in fields:
            _keys(field, FIELD_KEYS, 'campo decoder')
            label = field.get('name')
            _text(label, 120, 'nome campo')
            if label in names:
                raise MapError(f'campo duplicato: {label}')
            names.add(label)
            _text(field.get('output'), 120, f'{label}.output', required=False)
            _text(field.get('unit'), 32, f'{label}.unit', required=False)
            if 'unit' not in field or 'factor' not in field:
                raise MapError(f'{label}: factor e unit (anche null) obbligatori')
            kind = field.get('type')
            if kind not in TYPES:
                raise MapError(f'{label}: tipo sconosciuto {kind!r}')
            factor = field['factor']
            if isinstance(factor, bool) or not isinstance(factor, (int, float)) or factor != factor:
                raise MapError(f'{label}: factor non numerico')
            regs = field.get('regs')
            if not isinstance(regs, list) or not 1 <= len(regs) <= 64 or \
                    not all(isinstance(r, int) and not isinstance(r, bool) and 0 <= r <= 65535 for r in regs) \
                    or len(set(regs)) != len(regs):
                raise MapError(f'{label}: regs non validi')
            words = TYPES[kind]
            if words is not None and len(regs) != words:
                raise MapError(f'{label}: {kind} richiede {words} registri, trovati {len(regs)}')
            uncovered = [r for r in regs if r not in read]
            if uncovered:
                raise MapError(f'{label}: registri {uncovered} non letti dai blocchi')

    provenance = entry['provenance']
    _keys(provenance, PROVENANCE_KEYS, 'provenance')
    if provenance.get('verification') not in VERIFICATION:
        raise MapError('provenance.verification non valido')
    sources = provenance.get('sources')
    if not isinstance(sources, list) or not sources:
        raise MapError('provenance.sources vuoto')
    for source in sources:
        _keys(source, SOURCE_KEYS, 'provenance.sources')
        _text(source.get('project'), 120, 'source.project')
        _text(source.get('path'), 500, 'source.path')
        commit = source.get('commit', 'x')
        if commit is not None and not (isinstance(commit, str) and COMMIT.fullmatch(commit)):
            raise MapError('source.commit non valido (hash o null se non versionato)')
        if commit is None and not SHA256.fullmatch(str(source.get('sha256', ''))):
            raise MapError('source non versionata senza sha256')
    documents = provenance.get('documents')
    if not isinstance(documents, list):
        raise MapError('provenance.documents deve essere una lista')
    for document in documents:
        _keys(document, DOCUMENT_KEYS, 'provenance.documents')
        _text(document.get('title'), 500, 'document.title')
        if 'sha256' in document and not SHA256.fullmatch(str(document['sha256'])):
            raise MapError('document.sha256 non valido')
    _text(provenance.get('notes'), 4000, 'provenance.notes', required=False)
    doubts = provenance.get('doubts', [])
    if not isinstance(doubts, list) or not all(isinstance(item, str) and item for item in doubts):
        raise MapError('provenance.doubts deve essere una lista di testi')

    for text in _strings(entry):
        for pattern in blocked:
            if pattern.search(text):
                raise MapError(f'testo con parola bloccata ({describe(pattern)})'
                               + ('' if pattern.pattern.startswith(PRIVATE_PREFIX) else f': {text[:80]!r}'))


def load_maps(root: Path = MAPS) -> list[tuple[Path, dict]]:
    result = []
    for path in sorted(root.glob('*/*.json')):
        try:
            result.append((path, json.loads(path.read_text(encoding='utf-8'))))
        except json.JSONDecodeError as error:
            raise MapError(f'{path.relative_to(root.parent)}: JSON non valido: {error}') from None
    stray = [p for p in root.rglob('*') if p.is_file() and p.suffix == '.json' and p.parent.parent != root]
    if stray:
        raise MapError(f'mappe fuori da maps/<family>/: {[str(p) for p in stray]}')
    return result


def validate(root: Path = MAPS, forbidden: list[re.Pattern] | None = None, check_format: bool = True,
             require_words: bool = False) -> list[dict]:
    blocked = load_forbidden(require_words=require_words) if forbidden is None else forbidden
    errors, names, maps = [], set(), []
    for path, entry in load_maps(root):
        where = path.relative_to(root.parent)
        try:
            validate_map(entry, blocked, path)
            if entry['name'] in names:
                raise MapError('nome duplicato')
            if check_format and path.read_text(encoding='utf-8') != pretty(entry):
                raise MapError('formato non canonico: eseguire tools/build.py --format')
        except MapError as error:
            errors.append(f'{where}: {error}')
            continue
        names.add(entry['name'])
        maps.append(entry)
    errors += check_links(maps)
    if root == MAPS:
        errors += scan_repository(ROOT, blocked)
    if errors:
        raise MapError('\n'.join(errors))
    if not maps:
        raise MapError('nessuna mappa')
    return maps


def check_links(maps: list[dict]) -> list[str]:
    """``check`` names an existing quick-check map, published whenever the full map is."""
    by_name = {entry['name']: entry for entry in maps}
    errors = []
    owners = {}
    for entry in maps:
        for alias in entry.get('aliases', []):
            if alias in by_name:
                errors.append(f'{entry["name"]}: l\'alias {alias!r} è il nome di una mappa')
            elif alias in owners:
                errors.append(f'{entry["name"]}: l\'alias {alias!r} è già di {owners[alias]!r}')
            owners[alias] = entry['name']
    for entry in maps:
        if entry.get('check') in owners:
            errors.append(f'{entry["name"]}: check indica l\'alias {entry["check"]!r}, '
                          f'usare il nome canonico {owners[entry["check"]]!r}')
            continue
        target = by_name.get(entry.get('check'))
        if 'check' not in entry:
            continue
        if target is None:
            errors.append(f'{entry["name"]}: mappa di check {entry["check"]!r} inesistente')
        elif 'check' in target:
            errors.append(f'{entry["name"]}: la mappa di check {target["name"]!r} ha a sua volta un check')
        elif entry['status'] in PUBLISHED and target['status'] not in PUBLISHED:
            errors.append(f'{entry["name"]}: la mappa di check {target["name"]!r} non è nel pacchetto')
    return errors


def alias_entry(entry: dict, alias: str) -> dict:
    """Compatibility entry of an alias: the canonical definition under the former name.

    Consumers that do not resolve ``aliases`` yet keep finding the configured name;
    ``alias_of`` names the canonical map.
    """
    copy = {key: entry[key] for key in (*PACKAGE_KEYS, 'check') if key in entry}
    family = entry['family']
    copy.update(name=alias, directory=f'{family}/{alias.removeprefix(family + "-")}', **{ALIAS_OF: entry['name']})
    return copy


def bundle(maps: list[dict]) -> bytes:
    published = []
    for entry in maps:
        if entry['status'] in PUBLISHED:
            published.append({key: entry[key] for key in (*PACKAGE_KEYS, *OPTIONAL_KEYS) if key in entry})
            published += [alias_entry(entry, alias) for alias in entry.get('aliases', [])]
    published.sort(key=lambda item: item['name'])
    return canonical({'schema_version': SCHEMA_VERSION, 'maps': published})


def manifest(payload: bytes, source_commit: str | None = None) -> bytes:
    digest = hashlib.sha256(payload).hexdigest()
    document = {'schema_version': SCHEMA_VERSION, 'version': digest[:16], 'sha256': digest,
                'size': len(payload), 'map_count': len(json.loads(payload)['maps']),
                'bundle': 'catalog.json'}
    if source_commit:
        if not COMMIT.fullmatch(source_commit):
            raise MapError('source_commit non valido')
        document['source_commit'] = source_commit
    return canonical(document)


def git_commit() -> str | None:
    try:
        result = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True,
                                text=True, timeout=10, check=True)
        dirty = subprocess.run(['git', '-C', str(ROOT), 'status', '--porcelain', '--', 'maps', 'tools', 'config'],
                               capture_output=True, text=True, timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return None if dirty else result.stdout.strip()


def build(output: Path = DIST, source_commit: str | None = None,
          require_words: bool = False) -> tuple[Path, Path]:
    payload = bundle(validate(require_words=require_words))
    output.mkdir(parents=True, exist_ok=True)
    (output / 'catalog.json').write_bytes(payload)
    (output / 'manifest.json').write_bytes(manifest(payload, source_commit))
    return output / 'manifest.json', output / 'catalog.json'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--check', action='store_true', help='valida soltanto')
    parser.add_argument('--format', action='store_true', help='riscrive le mappe in formato canonico')
    parser.add_argument('--output', type=Path, default=DIST)
    parser.add_argument('--release', action='store_true',
                        help="richiede l'elenco privato delle parole vietate (obbligatorio per le release)")
    parser.add_argument('--source-commit', help='commit da registrare nel manifest (predefinito: HEAD se pulito)')
    args = parser.parse_args()
    try:
        if args.format:
            for path, entry in load_maps():
                path.write_text(pretty(entry), encoding='utf-8')
        if not private_words_path().is_file():
            print(f'AVVISO: elenco privato delle parole vietate assente ({private_words_path()})', file=sys.stderr)
        maps = validate(require_words=args.release)
        if args.check:
            published = [entry for entry in maps if entry['status'] in PUBLISHED]
            aliases = sum(len(entry.get('aliases', [])) for entry in published)
            print(f'{len(maps)} mappe valide, {len(published)} nel pacchetto (+{aliases} alias di compatibilità)')
            return 0
        manifest_path, _ = build(args.output, args.source_commit or git_commit(), args.release)
    except MapError as error:
        print(f'ERRORE\n{error}', file=sys.stderr)
        return 1
    info = json.loads(manifest_path.read_text())
    print(f"{info['map_count']} mappe, versione {info['version']}, sha256 {info['sha256']}, {info['size']} byte")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
