"""Compare published Modbus contracts, independently for each catalog format."""
from __future__ import annotations

import hashlib
import json


def canonical(value: object) -> bytes:
    """Same serialization as NoWireOS-U export_modbus_bundle.canonical."""
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':')) + '\n').encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def index(document):
    """Pin the exact published entry, including display metadata, per format."""
    names, versions = {}, {}
    for entry in document['maps']:
        name = entry['name']
        for key in [name, *entry.get('aliases', [])]:
            if key in names:
                raise ValueError(f'nome ambiguo: {key}')
            names[key] = name
        versions[name] = digest(entry)
    return {'catalog_sha256': digest(document), 'names': names, 'versions': versions}


def resolve(document, name, sha256=None, *, history=()):
    """Search history only for an explicit pin, never as an implicit fallback."""
    candidates = (document,) if sha256 is None else (document, *history)
    for candidate in candidates:
        if candidate['schema_version'] != document['schema_version']:
            continue
        # Catalogs are validated before lookup. Hash only the requested map.
        for entry in candidate['maps']:
            if name == entry['name'] or name in entry.get('aliases', []):
                if sha256 is None or digest(entry) == sha256:
                    return entry
                break
    raise KeyError(f'versione non disponibile per {name}')


def _contract(entry):
    # v1 nests the decoder and source URL inside modbus.
    if 'modbus' in entry:
        read = dict(entry['modbus'])
        read.pop('source', None)
        decoder = read.pop('decoder', {})
        return [read], decoder
    return entry['reads'], entry.get('decoder', {})


def _changes(old, new):
    before, dec1 = _contract(old)
    after, dec2 = _contract(new)
    for key in ('family', 'directory', 'role', 'check', 'writes'):
        if old.get(key) != new.get(key):
            yield 'red', key
    if before != after:
        yield 'red', 'reads'
    for key in sorted((dec1.keys() | dec2.keys()) - {'fields'}):
        if dec1.get(key) != dec2.get(key):
            yield 'red', 'decoder.' + key
    fields = {f['name']: f for f in dec1.get('fields', [])}
    current = {f['name']: f for f in dec2.get('fields', [])}
    for name, field in fields.items():
        if name not in current:
            yield 'red', 'removed:' + name
        elif current[name] != field:
            yield 'red', 'changed:' + name
    for name in sorted(current.keys() - fields.keys()):
        yield 'green', 'added:' + name
    if old['name'] != new['name']:
        yield 'yellow', 'rename'
    if set(old.get('aliases', [])) != set(new.get('aliases', [])):
        yield 'yellow', 'aliases'
    if old['status'] != new['status']:
        yield 'yellow', 'status'


def compare(previous, current):
    """One result per changed map. Keep all reasons even when severity differs."""
    if previous['schema_version'] != current['schema_version']:
        raise ValueError('formati diversi')
    old, new = index(previous), index(current)
    entries = {m['name']: m for m in current['maps']}
    owners = {}
    for name in old['versions']:
        owners.setdefault(new['names'].get(name), []).append(name)
    changes = []
    for entry in previous['maps']:
        name = entry['name']
        target = new['names'].get(name)
        if target is None:
            reasons = [('red', 'missing')]
        else:
            reasons = list(_changes(entry, entries[target]))
            if len(owners[target]) > 1:
                reasons.append(('red', 'merged'))
            for alias in entry.get('aliases', []):
                if new['names'].get(alias) != target:
                    reasons.append(('red', 'lost_alias:' + alias))
        if not reasons and old['versions'][name] != new['versions'].get(target):
            reasons.append(('yellow', 'metadata_or_order'))
        if reasons:
            levels = {color for color, _ in reasons}
            changes.append({'name': name, 'target': target, 'before': old['versions'][name],
                            'after': new['versions'].get(target),
                            'level': next(level for level in ('red', 'yellow', 'green') if level in levels),
                            'reasons': [reason for _, reason in reasons]})
    for name in sorted(entries.keys() - owners.keys()):
        changes.append({'name': name, 'target': name, 'before': None, 'after': new['versions'][name],
                        'level': 'green', 'reasons': ['new']})
    # The v2 vocabulary is shared. Track unit/class changes even for unused entries.
    for section in ('fields', 'patterns', 'writes', 'write_patterns'):
        latest = {f['name']: f for f in current.get('vocabulary', {}).get(section, [])}
        for item in previous.get('vocabulary', {}).get(section, []):
            value = latest.get(item['name'])
            if value != item:
                breaking = not value or any(value[k] != item[k] for k in ('unit', 'class'))
                changes.append({'name': item['name'], 'level': 'red' if breaking else 'yellow',
                                'reasons': ['vocabulary.' + section]})
    # A new field may be additive but still modifies the installed entry.
    for change in changes:
        change['blocks_release'] = change['level'] == 'red' or change.get('before') is not None
    return {'previous': old['catalog_sha256'], 'current': new['catalog_sha256'], 'changes': changes}
