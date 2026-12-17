#!/usr/bin/env python3
"""Validate the Modbus maps and build the release bundle.

    python3 tools/build.py                 # valida e scrive dist/catalog.json e dist/manifest.json
    python3 tools/build.py --check         # valida soltanto
    python3 tools/build.py --compare latest  # confronta con l'ultimo tag locale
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
import io
import json
import math
import os
import re
import subprocess
import sys
import tarfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import compatibility
from compatibility import canonical

MAPS = ROOT / 'maps'
DIST = ROOT / 'dist'
FORBIDDEN_PATTERNS = ROOT / 'config/forbidden-patterns.txt'
VOCABULARY = ROOT / 'config/fields_it.json'
VOCABULARY_EN = ROOT / 'config/fields_en.json'   # set inglese, file separato
PRIVATE_WORDS_VARIABLE = 'MODBUS_MAPS_PRIVATE_WORDS'
SCAN_SKIP_DIRS = {'.git', 'dist', '__pycache__'}
SCAN_SUFFIXES = {'.json', '.md', '.py', '.txt', '.yml', '.yaml', '.toml', '.cfg', '.sh', ''}

# Source maps use format 2 (``reads``/``decoder``/``writes``). Two bundles are built from them:
# v1 (catalog.json, unchanged for the consumers of the first format: one read function per map,
# no writes) and v2 (catalog-v2.json, complete).
SCHEMA_VERSION = 1
SCHEMA_V2 = 2
PACKAGE_KEYS = ('name', 'directory', 'family', 'firm', 'model', 'description', 'modbus', 'status')
V2_PACKAGE_KEYS = ('name', 'directory', 'family', 'firm', 'model', 'description', 'status', 'role', 'check',
                   'aliases', 'source', 'reads', 'decoder', 'writes')
# Optional link from a full map to its quick-check map (published as well) and former
# names of the same definition (aliases), so that one map has one definition only:
# consumers resolve a former name through ``aliases`` (no duplicate entries in the bundle).
# ``writes``: writable registers and coils (setpoints, commands), kept apart from ``modbus``,
# which stays read-only (function 1-4) for the polling engines.
# ``role: "check"`` marks a quick-check map explicitly (v2 only), independent of its name.
OPTIONAL_KEYS = ('role', 'check', 'aliases', 'source', 'decoder', 'writes')
ROLES = {'check'}
V1_OPTIONAL_KEYS = ('check', 'aliases')
MAP_KEYS = set(V2_PACKAGE_KEYS) | {'provenance'}
READ_KEYS = {'function', 'registers', 'extent'}
MODBUS_KEYS = {'function', 'registers', 'source', 'extent', 'decoder'}
DECODER_KEYS = {'kind', 'class_name', 'model', 'rated_power_w', 'fields', 'layout', 'blocks'}
LAYOUT_KEYS = {'type', 'inverters', 'tail', 'anchor'}
BLOCK_KEYS = {'kind', 'description', 'size', 'signature', 'fields'}
FIELD_KEYS = {'name', 'function', 'regs', 'type', 'factor', 'unit'}
VOCABULARY_KEYS = {'name', 'unit', 'class', 'description'}
WRITE_KEYS = {'name', 'function', 'regs', 'type', 'factor', 'unit', 'min', 'max', 'values',
              'persistent', 'description'}
# 5 = write single coil, 6 = write single register, 16 = write multiple registers.
WRITE_FUNCTIONS = {5, 6, 16}
PROVENANCE_KEYS = {'sources', 'documents', 'verification', 'notes', 'doubts', 'shared_fields', 'raw_blocks'}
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


def pretty(entry: dict) -> str:
    """Canonical source formatting: indented, one decoder field per line."""
    def dump(value, indent):
        pad, inner = '  ' * indent, '  ' * (indent + 1)
        if isinstance(value, dict) and value:
            items = [f'{inner}{json.dumps(key, ensure_ascii=False)}: {dump(item, indent + 1)}'
                     for key, item in value.items()]
            return '{\n' + ',\n'.join(items) + f'\n{pad}}}'
        compact = isinstance(value, list) and \
            all(isinstance(item, dict) and ('regs' in item or 'registers' in item) for item in value)
        if isinstance(value, list) and value and not compact:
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




class Vocabulary:
    """Common names of the decoded fields (config/fields_it.json) and their canonical unit."""

    def __init__(self, document: dict):
        if document.get('schema_version') != 1:
            raise MapError('vocabolario: schema_version non supportato')
        self.document = document
        self.units, self.patterns = {}, []
        self.write_units, self.write_patterns = {}, []
        for key in ('fields', 'patterns', 'writes', 'write_patterns'):
            for item in document.get(key) or []:
                if not isinstance(item, dict) or set(item) != VOCABULARY_KEYS:
                    raise MapError(f'vocabolario: voce non valida {item!r}')
                _text(item['description'], 500, 'vocabolario.description')
                name = item['name']
                units = self.units if key in ('fields', 'patterns') else self.write_units
                patterns = self.patterns if key in ('fields', 'patterns') else self.write_patterns
                if key in ('fields', 'writes'):
                    if not re.fullmatch(r'[a-z][a-z0-9_]*', name) or name in units:
                        raise MapError(f'vocabolario: nome non valido o ripetuto {name!r}')
                    units[name] = item['unit']
                else:
                    if name.count('{n}') != 1 or not re.fullmatch(r'[a-z][a-z0-9_]*', name.replace('{n}', 'n')):
                        raise MapError(f'vocabolario: schema non valido {name!r}')
                    regex = re.escape(name).replace(r'\{n\}', '([1-9][0-9]*)')
                    patterns.append((re.compile(regex), item['unit']))

    def unit(self, name: str):
        """Canonical unit of a field name; ``...`` for vendor fields (any unit); KeyError if unknown."""
        if re.fullmatch(r'x_[A-Za-z0-9_]+', name):
            return ...
        match = re.fullmatch(r'(.+)_sf', name)
        if match:
            self.unit(match.group(1))
            return None
        match = re.fullmatch(r'(.+)_unit_[1-9][0-9]*', name)
        if match:
            return self.unit(match.group(1))
        if name in self.units:
            return self.units[name]
        for pattern, unit in self.patterns:
            if pattern.fullmatch(name):
                return unit
        raise KeyError(name)


    def write_unit(self, name: str):
        """Canonical unit of a write name; ``...`` for vendor writes; KeyError if unknown."""
        if re.fullmatch(r'x_[A-Za-z0-9_]+', name):
            return ...
        if name in self.write_units:
            return self.write_units[name]
        for pattern, unit in self.write_patterns:
            if pattern.fullmatch(name):
                return unit
        raise KeyError(name)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise MapError(f'chiave JSON duplicata: {key}')
        result[key] = value
    return result


def load_vocabulary(path: Path = VOCABULARY) -> Vocabulary:
    try:
        return Vocabulary(json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_keys))
    except (OSError, json.JSONDecodeError, MapError) as error:
        raise MapError(f'vocabolario {path.name} non leggibile: {error}') from None


def check_translation(base: Vocabulary, path: Path = VOCABULARY_EN) -> Vocabulary:
    """The English set is a separate file: same names, units and order, only texts differ."""
    other = load_vocabulary(path)
    for key in ('fields', 'patterns', 'writes', 'write_patterns'):
        mine = [(x['name'], x['unit']) for x in base.document.get(key) or []]
        theirs = [(x['name'], x['unit']) for x in other.document.get(key) or []]
        if mine != theirs:
            diff = sorted(set(mine) ^ set(theirs)) or ['ordine diverso']
            raise MapError(f'{path.name}: {key} non allineato a {VOCABULARY.name}: {diff[:5]}')
    return other


def _number(value) -> bool:
    return type(value) is int or (isinstance(value, float) and math.isfinite(value))


def validate_fields(fields, read: dict, vocabulary: Vocabulary | None = None, size: int | None = None) -> None:
    """Decoder fields: absolute registers covered by the reads, or offsets inside a block of ``size``."""
    if not isinstance(fields, list) or not fields:
        raise MapError('decoder.fields vuoto')
    names, used = set(), set()
    for field in fields:
        _keys(field, FIELD_KEYS, 'campo decoder')
        label = field.get('name')
        _text(label, 120, 'nome campo')
        if label in names:
            raise MapError(f'campo duplicato: {label}')
        names.add(label)
        _text(field.get('unit'), 32, f'{label}.unit', required=False)
        if 'unit' not in field or 'factor' not in field:
            raise MapError(f'{label}: factor e unit (anche null) obbligatori')
        if vocabulary is not None:
            try:
                unit = vocabulary.unit(label)
            except KeyError:
                raise MapError(f'{label}: nome fuori vocabolario (config/fields_it.json; campi propri: x_…)') from None
            if unit is not ... and field['unit'] != unit:
                raise MapError(f'{label}: unità {field["unit"]!r}, attesa {unit!r} (riportare la scala con factor)')
        if 'function' in field:
            function = field['function']
            if type(function) is not int or function not in read:
                raise MapError(f'{label}: function {function!r} non presente in reads')
        elif len(read) == 1:
            function = next(iter(read))
        else:
            raise MapError(f'{label}: con più letture indicare function')
        kind = field.get('type')
        factor = field['factor']
        if not _number(factor) or factor == 0:
            raise MapError(f'{label}: factor non numerico o nullo')
        regs = field.get('regs')
        if not isinstance(regs, list) or not 1 <= len(regs) <= 64 or \
                not all(isinstance(r, int) and not isinstance(r, bool) and 0 <= r <= 65535 for r in regs) \
                or len(set(regs)) != len(regs):
            raise MapError(f'{label}: regs non validi')
        if function in (1, 2):
            if kind != 'bool' or len(regs) != 1:
                raise MapError(f'{label}: bobine e ingressi (funzioni 1, 2) sono «bool» a un indirizzo')
        elif kind not in TYPES:
            raise MapError(f'{label}: tipo sconosciuto {kind!r}')
        elif TYPES[kind] is not None and len(regs) != TYPES[kind]:
            raise MapError(f'{label}: {kind} richiede {TYPES[kind]} registri, trovati {len(regs)}')
        if size is None:
            uncovered = [r for r in regs if r not in read[function]]
            if uncovered:
                raise MapError(f'{label}: registri {uncovered} non letti dai blocchi della funzione {function}')
        else:
            if max(regs) >= size:
                raise MapError(f'{label}: offset {max(regs)} oltre la dimensione del blocco ({size})')
            if used & set(regs):
                raise MapError(f'{label}: registri sovrapposti a un altro campo del blocco')
            used |= set(regs)


def validate_layout(decoder: dict, read: dict, vocabulary: Vocabulary | None = None) -> None:
    """Area decoder: a repeated block (one of ``inverters``) then the ``tail`` blocks, from offset 0.

    The repeat count is recognised at run time by the ``signature`` of the ``anchor`` block;
    field registers are offsets inside their block.
    """
    if 'fields' in decoder:
        raise MapError('decoder: layout e fields sono alternativi')
    if len(read) != 1 or next(iter(read)) not in (3, 4):
        raise MapError('decoder.layout: una sola lettura, funzione 3 o 4')
    layout, blocks = decoder['layout'], decoder.get('blocks')
    if not isinstance(layout, dict):
        raise MapError('decoder.layout non valido')
    _keys(layout, LAYOUT_KEYS, 'decoder.layout')
    _text(layout.get('type'), 60, 'layout.type')
    if not isinstance(blocks, dict) or not blocks:
        raise MapError('decoder.blocks vuoto')
    repeated, tail = layout.get('inverters'), layout.get('tail')
    if not isinstance(repeated, list) or not repeated or not isinstance(tail, list) or not tail:
        raise MapError('layout: inverters e tail devono essere liste non vuote')
    named = repeated + tail
    if len(set(named)) != len(named) or set(named) != set(blocks):
        raise MapError('layout: ogni blocco va nominato una sola volta in inverters o tail')
    anchor = layout.get('anchor')
    if anchor not in tail or not (blocks[anchor].get('signature')):
        raise MapError('layout.anchor deve essere un blocco di tail con signature')
    for name, block in blocks.items():
        if not isinstance(block, dict):
            raise MapError(f'blocco {name}: non valido')
        _keys(block, BLOCK_KEYS, f'blocco {name}')
        _text(block.get('kind'), 60, f'{name}.kind')
        _text(block.get('description'), 500, f'{name}.description')
        size = block.get('size')
        if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= 65535:
            raise MapError(f'blocco {name}: size non valido')
        validate_fields(block.get('fields'), read, vocabulary, size)
        fields = {field['name'] for field in block['fields']}
        for key, bounds in (block.get('signature') or {}).items():
            if key not in fields or not isinstance(bounds, list) or len(bounds) != 2 or \
                    not all(_number(value) for value in bounds) or bounds[0] > bounds[1]:
                raise MapError(f'blocco {name}: signature {key!r} non valida ([minimo, massimo] di un campo)')


def validate_write_value(write, value):
    """Use exact decimal ratios so that a legal step such as 0.3 / 0.1 passes."""
    kind = write['type']
    raw = Fraction(str(value)) / Fraction(str(write['factor']))
    if kind.startswith('float'):
        valid = abs(raw) <= (2**24 - 1) * 2**104
    elif kind == 'string':
        valid = False
    else:
        bits = 1 if kind == 'bool' else 16 * len(write['regs'])
        unsigned = kind == 'bool' or kind.startswith('u')
        low = 0 if unsigned else -(2 ** (bits - 1))
        valid = raw.denominator == 1 and low <= raw < low + 2**bits
    if not valid:
        raise MapError(f"{write['name']}: {value} non rappresentabile con {kind} e factor {write['factor']}")


def validate_writes(writes, vocabulary: Vocabulary | None = None) -> None:
    """Writable points: value_raw = value / factor, written with the given function."""
    if not isinstance(writes, list) or not writes:
        raise MapError('writes deve essere una lista non vuota')
    names, occupied = set(), set()
    for write in writes:
        if not isinstance(write, dict):
            raise MapError('writes: voce non valida')
        _keys(write, WRITE_KEYS, 'scrittura')
        label = write.get('name')
        _text(label, 120, 'nome scrittura')
        if label in names:
            raise MapError(f'scrittura duplicata: {label}')
        names.add(label)
        missing = sorted({'function', 'regs', 'type', 'factor', 'unit', 'description'} - set(write))
        if missing:
            raise MapError(f'{label}: campi mancanti {missing}')
        _text(write['description'], 500, f'{label}.description')
        _text(write['unit'], 32, f'{label}.unit', required=False)
        if vocabulary is not None:
            try:
                unit = vocabulary.write_unit(label)
            except KeyError:
                raise MapError(f'{label}: scrittura fuori vocabolario (config/fields_it.json «writes»; proprie: x_…)') from None
            if unit is not ... and write['unit'] != unit:
                raise MapError(f'{label}: unità {write["unit"]!r}, attesa {unit!r} (riportare la scala con factor)')
        function, kind, regs = write['function'], write['type'], write['regs']
        if type(function) is not int or function not in WRITE_FUNCTIONS:
            raise MapError(f'{label}: function di scrittura ammesse 5, 6, 16')
        if not isinstance(regs, list) or not 1 <= len(regs) <= 64 or \
                not all(isinstance(r, int) and not isinstance(r, bool) and 0 <= r <= 65535 for r in regs) \
                or regs != list(range(regs[0], regs[0] + len(regs))):
            raise MapError(f'{label}: regs devono essere indirizzi contigui crescenti')
        if function == 5:
            if kind != 'bool' or len(regs) != 1:
                raise MapError(f'{label}: la funzione 5 scrive una bobina «bool»')
        elif kind not in TYPES:
            raise MapError(f'{label}: tipo sconosciuto {kind!r}')
        elif TYPES[kind] is not None and len(regs) != TYPES[kind]:
            raise MapError(f'{label}: {kind} richiede {TYPES[kind]} registri, trovati {len(regs)}')
        elif function == 6 and len(regs) != 1:
            raise MapError(f'{label}: la funzione 6 scrive un solo registro (usare 16)')
        addresses = {(function == 5, r) for r in regs}  # FC06 and FC16 share holding registers
        if occupied & addresses:
            raise MapError(f'{label}: scritture sovrapposte')
        occupied.update(addresses)
        if not _number(write['factor']) or write['factor'] == 0:
            raise MapError(f'{label}: factor non numerico o nullo')
        for key in ('min', 'max'):
            if key in write and not _number(write[key]):
                raise MapError(f'{label}: {key} non numerico')
            if key in write:
                validate_write_value(write, write[key])
        if 'min' in write and 'max' in write and write['min'] > write['max']:
            raise MapError(f'{label}: min maggiore di max')
        if 'persistent' in write and not isinstance(write['persistent'], bool):
            raise MapError(f'{label}: persistent deve essere true o false')
        if 'values' in write:
            values = write['values']
            if not isinstance(values, list) or not values:
                raise MapError(f'{label}: values deve essere una lista non vuota')
            seen = set()
            for item in values:
                if not isinstance(item, dict) or set(item) != {'value', 'label'} or not _number(item['value']) \
                        or item['value'] in seen:
                    raise MapError(f'{label}: values richiede voci uniche {{"value", "label"}}')
                _text(item['label'], 120, f'{label}.values.label')
                value = item['value']
                validate_write_value(write, value)
                if not write.get('min', value) <= value <= write.get('max', value):
                    raise MapError(f'{label}: valore fuori dai limiti')
                seen.add(value)

def field_signature(entry, field):
    function = field.get('function', entry['reads'][0]['function'])
    kind = field['type']
    if kind in ('slong', 'slong_cdab'):
        kind = kind[1:]
    return function, tuple(field['regs']), kind, field['factor'], field['unit']


def validate_coverage(entry):
    """Source-only declarations must exactly match intentional reuse and raw blocks."""
    fields = entry.get('decoder', {}).get('fields', [])
    used, groups, raw = {}, {}, []
    for field in fields:
        signature = field_signature(entry, field)
        function, regs = signature[:2]
        for address in regs:
            previous = used.setdefault((function, address), signature)
            if previous != signature:
                raise MapError(f"{field['name']}: decodifica incompatibile al registro {address}")
        groups.setdefault(signature, []).append(field['name'])
    shared = [names for names in groups.values() if len(names) > 1]
    if entry['provenance'].get('shared_fields', []) != shared:
        raise MapError(f'provenance.shared_fields deve indicare le sole condivisioni effettive: {shared}')
    if fields:
        for read in entry['reads']:
            function = read['function']
            tokens = []
            for token in read['registers'].split():
                first, count = parse_registers(token)[0]
                if not any((function, r) in used for r in range(first, first + count)):
                    tokens.append(token)
            if tokens:
                raw.append({'function': function, 'registers': ' '.join(tokens)})
    if entry['provenance'].get('raw_blocks', []) != raw:
        raise MapError(f'provenance.raw_blocks deve indicare i blocchi senza campi: {raw}')


def validate_map(entry: dict, blocked: list[re.Pattern], path: Path | None = None,
                 vocabulary: Vocabulary | None = None) -> None:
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
    if 'role' in entry and entry['role'] not in ROLES:
        raise MapError(f'role ammesso solo {sorted(ROLES)}')
    if entry.get('role') == 'check' and 'check' in entry:
        raise MapError('una mappa con role «check» non indica a sua volta un check')
    if 'check' in entry and (not isinstance(entry['check'], str) or not NAME.fullmatch(entry['check'])
                             or entry['check'] == name):
        raise MapError('check deve indicare il nome di un\'altra mappa')
    if 'aliases' in entry:
        aliases = entry['aliases']
        if not isinstance(aliases, list) or not aliases or len(set(map(str, aliases))) != len(aliases) \
                or not all(isinstance(alias, str) and NAME.fullmatch(alias) and alias != name for alias in aliases):
            raise MapError('aliases deve essere una lista di nomi diversi dal nome della mappa')

    _text(entry.get('source'), 500, 'source', required=False)
    reads = entry['reads']
    if not isinstance(reads, list) or not reads:
        raise MapError('reads deve essere una lista non vuota')
    read = {}
    for item in reads:
        if not isinstance(item, dict):
            raise MapError('reads: voce non valida')
        _keys(item, READ_KEYS, 'lettura')
        function = item.get('function')
        if not isinstance(function, int) or isinstance(function, bool) or function not in (1, 2, 3, 4):
            raise MapError('function di lettura deve essere 1–4')
        if function in read:
            raise MapError(f'funzione {function} ripetuta in reads: riunire i blocchi')
        if 'extent' in item and item['extent'] != 'auto':
            raise MapError('extent ammesso solo «auto»')
        blocks = parse_registers(item.get('registers'))
        read[function] = {address for first, count in blocks for address in range(first, first + count)}
        if len(read[function]) != sum(count for _, count in blocks):
            raise MapError(f'blocchi sovrapposti nella funzione {function}')
        if entry.get('role') == 'check' and (len(reads) != 1 or len(blocks) != 1 or
                blocks[0][1] > MAX_REQUEST or 'extent' in item or 'writes' in entry):
            raise MapError('check: ammessa una sola richiesta breve, senza scritture')
    if 'decoder' in entry:
        decoder = entry['decoder']
        _keys(decoder, DECODER_KEYS, 'decoder')
        for key in ('kind', 'class_name', 'model'):
            _text(decoder.get(key), 120, f'decoder.{key}', required=False)
        power = decoder.get('rated_power_w')
        if power is not None and not _number(power):
            raise MapError('decoder.rated_power_w non numerico')
        if 'layout' in decoder:
            validate_layout(decoder, read, vocabulary)
        else:
            validate_fields(decoder.get('fields'), read, vocabulary)

    if 'writes' in entry:
        validate_writes(entry['writes'], vocabulary)

    provenance = entry['provenance']
    _keys(provenance, PROVENANCE_KEYS, 'provenance')
    validate_coverage(entry)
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
            result.append((path, json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)))
        except (json.JSONDecodeError, MapError) as error:
            raise MapError(f'{path.relative_to(root.parent)}: JSON non valido: {error}') from None
    stray = [p for p in root.rglob('*') if p.is_file() and p.suffix == '.json' and p.parent.parent != root]
    if stray:
        raise MapError(f'mappe fuori da maps/<family>/: {[str(p) for p in stray]}')
    return result


def validate(root: Path = MAPS, forbidden: list[re.Pattern] | None = None, check_format: bool = True,
             require_words: bool = False) -> list[dict]:
    blocked = load_forbidden(require_words=require_words) if forbidden is None else forbidden
    vocabulary = load_vocabulary()
    check_translation(vocabulary)
    errors, names, maps = [], set(), []
    for path, entry in load_maps(root):
        where = path.relative_to(root.parent)
        try:
            validate_map(entry, blocked, path, vocabulary)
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


def compare_check(entry, target):
    """A check can include identity registers absent from the telemetry."""
    prefix = f"{entry['name']} → {target['name']}"
    if target['reads'][0]['function'] not in {r['function'] for r in entry['reads']}:
        return [f'{prefix}: funzione di lettura diversa']
    fields = entry.get('decoder', {}).get('fields', [])
    signatures = {field['name']: field_signature(entry, field) for field in fields}
    occupied = {(fc, address) for fc, regs, *_ in signatures.values() for address in regs}
    errors = []
    for field in target.get('decoder', {}).get('fields', []):
        name = field['name']
        signature = field_signature(target, field)
        fc, regs = signature[:2]
        overlaps = any((fc, address) in occupied for address in regs)
        if (name in signatures or overlaps) and signatures.get(name) != signature:
            errors.append(f'{prefix}: campo {name} incoerente con la telemetria')
    return errors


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
        elif target.get('role') != 'check':
            errors.append(f'{entry["name"]}: la mappa di check {target["name"]!r} non ha role «check»')
        elif entry['status'] in PUBLISHED and target['status'] not in PUBLISHED:
            errors.append(f'{entry["name"]}: la mappa di check {target["name"]!r} non è nel pacchetto')
        else:
            errors.extend(compare_check(entry, target))
    referenced = {entry.get('check') for entry in maps}
    for entry in maps:
        if entry.get('role') == 'check' and entry['name'] not in referenced:
            errors.append(f'{entry["name"]}: role «check» ma nessuna mappa la indica in check')
    return errors


def to_v1(entry: dict) -> dict | None:
    """Entry of the first package format, or None if it cannot be expressed (several reads, layout)."""
    if len(entry['reads']) != 1 or 'layout' in entry.get('decoder', {}):
        return None
    read = entry['reads'][0]
    modbus = {'function': read['function'], 'registers': read['registers']}
    for key in ('extent',):
        if key in read:
            modbus[key] = read[key]
    if 'source' in entry:
        modbus['source'] = entry['source']
    if 'decoder' in entry and read['function'] in (3, 4):
        decoder = dict(entry['decoder'])
        decoder['fields'] = [{key: value for key, value in field.items() if key != 'function'}
                             for field in decoder['fields']]
        modbus['decoder'] = decoder
    result = {key: entry[key] for key in PACKAGE_KEYS if key in entry}
    result['modbus'] = modbus
    result.update({key: entry[key] for key in V1_OPTIONAL_KEYS if key in entry})
    return result


def v1_excluded(maps: list[dict]) -> list[str]:
    return sorted(entry['name'] for entry in maps if entry['status'] in PUBLISHED and to_v1(entry) is None)


def bundle(maps: list[dict]) -> bytes:
    """Package v1 (catalog.json): format of the first consumers."""
    published = [item for item in (to_v1(entry) for entry in maps if entry['status'] in PUBLISHED) if item]
    names = {item['name'] for item in published}
    for item in published:
        if item.get('check') not in names:
            item.pop('check', None)
    published.sort(key=lambda item: item['name'])
    return canonical({'schema_version': SCHEMA_VERSION, 'maps': published})


def bundle_v2(maps: list[dict], vocabulary: dict | None = None) -> bytes:
    """Package v2 (catalog-v2.json): several reads, decoder and writes."""
    published = [{key: entry[key] for key in V2_PACKAGE_KEYS if key in entry}
                 for entry in maps if entry['status'] in PUBLISHED]
    published.sort(key=lambda item: item['name'])
    if vocabulary is None:
        vocabulary = load_vocabulary().document
    return canonical({'schema_version': SCHEMA_V2, 'vocabulary': vocabulary, 'maps': published})


def manifest(payload: bytes, source_commit: str | None = None, name: str = 'catalog.json') -> bytes:
    digest = hashlib.sha256(payload).hexdigest()
    document = json.loads(payload)
    document = {'schema_version': document['schema_version'], 'version': digest[:16], 'sha256': digest,
                'size': len(payload), 'map_count': len(document['maps']), 'bundle': name}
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


def catalogs(maps, vocabulary=None):
    return {'catalog.json': bundle(maps), 'catalog-v2.json': bundle_v2(maps, vocabulary)}


def _git(*args):
    try:
        return subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True,
                              timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise MapError(f'Git non disponibile o riferimento non valido ({args[0]})') from error


def baseline(ref):
    """Read data only. Never run code or extract files from an older revision."""
    if ref == 'latest':
        tags = _git('tag', '--sort=-version:refname', '--list', 'v*').decode().splitlines()
        ref = next((t for t in tags if re.fullmatch(r'v[0-9]{4}\.[0-9]{2}\.[0-9]{2}(?:\.[0-9]+)?', t)), None)
        if not ref:
            raise MapError('nessun tag di release locale per il confronto')
        ref = 'refs/tags/' + ref
    commit = _git('rev-parse', '--verify', '--end-of-options', ref + '^{commit}').decode().strip()
    data = _git('archive', '--format=tar', commit, 'maps', 'config/fields_it.json')
    maps = []
    try:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            def read(member):
                if not member.isfile():
                    raise MapError('file storico non regolare')
                return json.load(archive.extractfile(member), object_pairs_hook=unique_keys)
            vocabulary = read(archive.getmember('config/fields_it.json'))
            for member in archive:
                if re.fullmatch(r'maps/[^/]+/[^/]+\.json', member.name):
                    maps.append(read(member))
        if not maps or not all('reads' in m for m in maps):
            raise MapError('riferimento privo di mappe in formato sorgente v2')
        return ref, commit, catalogs(maps, vocabulary)
    except (KeyError, TypeError, ValueError, tarfile.TarError) as error:
        raise MapError(f'catalogo storico non leggibile: {ref}') from error


def audit(payloads, reference, release=False):
    ref, commit, previous = baseline(reference)
    print(f'Confronto con {ref} ({commit[:12]})')
    report = {'schema_version': 1, 'source_commit': commit, 'catalogs': {}}
    blocked = False
    for name, payload in payloads.items():
        result = compatibility.compare(json.loads(previous[name]), json.loads(payload))
        report['catalogs'][name] = result
        changes = result['changes']
        counts = [sum(c['level'] == level for c in changes) for level in ('red', 'yellow', 'green')]
        print(f'{name}: {counts[0]} incompatibili, {counts[1]} da verificare, {counts[2]} aggiunte')
        print(f"  Voci che bloccano la release: {sum(c['blocks_release'] for c in changes)}")
        for change in changes:
            if change['blocks_release']:
                blocked = True
                print(f"  {change['name']} — {', '.join(change['reasons'][:5])}")
    if blocked and release:
        raise MapError('release bloccata: conservare le definizioni e i nomi pubblicati. '
                       'Generare il rapporto con --compare latest')
    report['blocks_release'] = blocked
    return report, previous


def write_catalogs(output, payloads, source_commit=None):
    output.mkdir(parents=True, exist_ok=True)
    versions = {}
    for name, payload in payloads.items():
        versions[name] = compatibility.index(json.loads(payload))
        (output / name).write_bytes(payload)
        (output / name.replace('catalog', 'manifest')).write_bytes(manifest(payload, source_commit, name))
    (output / 'map-versions.json').write_bytes(canonical({'schema_version': 1, 'catalogs': versions}))


def build(output: Path = DIST, source_commit: str | None = None,
          require_words: bool = False, *, compare=None, check=False) -> tuple[Path, Path]:
    maps = validate(require_words=require_words)
    payloads = catalogs(maps)
    comparison = None
    if require_words or compare:
        comparison = audit(payloads, 'latest' if require_words else compare, require_words)
    if check:
        published = [entry for entry in maps if entry['status'] in PUBLISHED]
        aliases = sum(len(entry.get('aliases', [])) for entry in published)
        writes = sum(len(entry.get('writes', [])) for entry in published)
        excluded = v1_excluded(maps)
        print(f'{len(maps)} mappe valide, {len(published)} nel pacchetto v2 ({aliases} alias, '
              f'{writes} scritture), {len(published) - len(excluded)} nel v1')
        if excluded:
            print(f'escluse dal v1 (più letture o decoder a layout): {", ".join(excluded)}')
    else:
        write_catalogs(output, payloads, source_commit)
        if comparison:
            report, previous = comparison
            commit = report['source_commit']
            write_catalogs(output / 'history' / commit, previous, commit)
            (output / 'compatibility.json').write_bytes(canonical(report))
    return output / 'manifest.json', output / 'catalog.json'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--check', action='store_true', help='valida soltanto')
    parser.add_argument('--format', action='store_true', help='riscrive le mappe in formato canonico')
    parser.add_argument('--output', type=Path, default=DIST)
    parser.add_argument('--release', action='store_true',
                        help="verifica elenco privato e immutabilità delle mappe dell'ultimo tag")
    parser.add_argument('--source-commit', help='commit da registrare nel manifest (predefinito: HEAD se pulito)')
    parser.add_argument('--compare', metavar='REF', help='confronta con un tag, commit o latest')
    args = parser.parse_args()
    if args.release and args.compare is not None:
        parser.error('--release usa sempre il tag più recente')
    try:
        if args.format:
            for path, entry in load_maps():
                path.write_text(pretty(entry), encoding='utf-8')
        if not private_words_path().is_file():
            print(f'AVVISO: elenco privato delle parole vietate assente ({private_words_path()})', file=sys.stderr)
        manifest_path, _ = build(args.output, args.source_commit or git_commit(), args.release,
                                 compare=args.compare, check=args.check)
        if args.check:
            return 0
    except MapError as error:
        print(f'ERRORE\n{error}', file=sys.stderr)
        return 1
    for path in (manifest_path, manifest_path.with_name('manifest-v2.json')):
        info = json.loads(path.read_text())
        print(f"{info['bundle']}: {info['map_count']} mappe, versione {info['version']}, "
              f"sha256 {info['sha256']}, {info['size']} byte")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
