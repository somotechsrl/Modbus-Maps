#!/usr/bin/env python3
"""Tests of the map validation and of the bundle (stdlib unittest).

    python3 -I tools/test_build.py
"""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402


def sample(**changes):
    entry = {
        'name': 'acme-meter', 'directory': 'acme/meter', 'family': 'acme', 'firm': 'Acme', 'model': 'M1',
        'description': 'Contatore di prova', 'status': 'active',
        'modbus': {'function': 3, 'registers': '4096:4', 'source': 'Manuale M1',
                   'decoder': {'kind': 'meter', 'fields': [
                       {'name': 'v', 'regs': [4096, 4097], 'type': 'ulong', 'factor': 0.1, 'unit': 'V'}]}},
        'provenance': {'sources': [{'project': 'Test', 'path': 'x.json', 'commit': 'abcdef1'}],
                       'documents': [], 'verification': 'documento'},
    }
    for path, value in changes.items():
        target = entry
        *parents, key = path.split('.')
        for parent in parents:
            target = target[parent]
        target[key] = value
    return entry


class RepositoryTest(unittest.TestCase):
    """The maps of the repository are valid and the bundle is deterministic."""

    def test_all_maps_are_valid(self):
        maps = build.validate()
        self.assertEqual(len({entry['name'] for entry in maps}), len(maps))

    def test_bundle_is_deterministic_and_matches_manifest(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            build.build(Path(first), 'abcdef1')
            build.build(Path(second), 'abcdef1')
            for name in ('catalog.json', 'manifest.json'):
                self.assertEqual((Path(first) / name).read_bytes(), (Path(second) / name).read_bytes())
            payload = (Path(first) / 'catalog.json').read_bytes()
            manifest = json.loads((Path(first) / 'manifest.json').read_text())
            digest = hashlib.sha256(payload).hexdigest()
            self.assertEqual(manifest, {'schema_version': 1, 'version': digest[:16], 'sha256': digest,
                                        'size': len(payload), 'map_count': len(json.loads(payload)['maps']),
                                        'bundle': 'catalog.json', 'source_commit': 'abcdef1'})

    def test_bundle_has_package_fields_only_sorted_and_no_drafts(self):
        maps = build.validate()
        document = json.loads(build.bundle(maps))
        self.assertEqual(document['schema_version'], 1)
        names = [item['name'] for item in document['maps']]
        self.assertEqual(names, sorted(names))
        self.assertTrue(all(set(build.PACKAGE_KEYS) <= set(item) <= set(build.PACKAGE_KEYS) | set(build.OPTIONAL_KEYS)
                            for item in document['maps'] if build.ALIAS_OF not in item))
        # One definition per map: every alias is a compatibility entry naming its canonical map.
        canonical = {item['name']: item for item in document['maps'] if build.ALIAS_OF not in item}
        for item in document['maps']:
            if build.ALIAS_OF in item:
                target = canonical[item[build.ALIAS_OF]]
                self.assertIn(item['name'], target['aliases'])
                self.assertEqual(item['modbus'], target['modbus'])
                self.assertNotIn('aliases', item)
        # Every check link of the bundle points at a map of the same bundle.
        names = {item['name'] for item in document['maps']}
        self.assertTrue(all(item['check'] in names for item in document['maps'] if 'check' in item))
        self.assertTrue(all(item['status'] in {'active', 'deprecated'} for item in document['maps']))
        drafts = {entry['name'] for entry in maps if entry['status'] == 'draft'}
        self.assertFalse(drafts & set(names))
        self.assertTrue(all('layout' not in item['modbus'].get('decoder', {}) for item in document['maps']))
        # Same bytes as NoWireOS-U export_modbus_bundle.canonical.
        self.assertEqual(build.bundle(maps), (json.dumps(document, ensure_ascii=False, sort_keys=True,
                                                         separators=(',', ':')) + '\n').encode())

    def test_sources_are_canonically_formatted(self):
        for path, entry in build.load_maps():
            self.assertEqual(path.read_text(encoding='utf-8'), build.pretty(entry), path)


PRIVATE = ('Impianto Esempio', 'Cliente Prova')


def forbidden():
    """Repository patterns + a synthetic private word list (the real one is not in the repository)."""
    with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8') as handle:
        handle.write('# prova\n' + '\n'.join(PRIVATE) + '\n')
    try:
        return build.load_forbidden(words=Path(handle.name), require_words=True)
    finally:
        Path(handle.name).unlink()


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.blocked = forbidden()

    def check(self, entry):
        build.validate_map(entry, self.blocked)

    def test_sample_is_valid(self):
        self.check(sample())

    def test_invalid_maps_are_refused(self):
        cases = {
            'nome': sample(name='Acme Meter'),
            'funzione di scrittura': sample(**{'modbus.function': 6}),
            'blocco vuoto': sample(**{'modbus.registers': '4096:0'}),
            'fuori intervallo': sample(**{'modbus.registers': '65535:2'}),
            'sintassi': sample(**{'modbus.registers': '4096-4'}),
            'spazi doppi': sample(**{'modbus.registers': '4096:4  4100'}),
            'zero iniziale': sample(**{'modbus.registers': '04096:4'}),
            'chiave sconosciuta': sample(**{'modbus.word_order': 'big'}),
            'chiave decoder': sample(**{'modbus.decoder.layout': {}}),
            'extent': sample(**{'modbus.extent': 'full'}),
            'status': sample(status='executable'),
            'verifica': sample(**{'provenance.verification': 'forse'}),
            'senza fonti': sample(**{'provenance.sources': []}),
        }
        for label, entry in cases.items():
            with self.subTest(label), self.assertRaises(build.MapError):
                self.check(entry)

    def test_invalid_fields_are_refused(self):
        good = sample()['modbus']['decoder']['fields'][0]
        cases = {
            'tipo': {**good, 'type': 'float'},
            'lunghezza': {**good, 'regs': [4096]},
            'non letto': {**good, 'regs': [4099, 4100]},
            'factor': {**good, 'factor': '0.1'},
            'factor bool': {**good, 'factor': True},
            'chiave': {**good, 'offset': 0},
            'unit mancante': {key: value for key, value in good.items() if key != 'unit'},
        }
        for label, field in cases.items():
            entry = sample()
            entry['modbus']['decoder']['fields'] = [field]
            with self.subTest(label), self.assertRaises(build.MapError):
                self.check(entry)

    def test_duplicate_field_names_are_refused(self):
        entry = sample()
        fields = entry['modbus']['decoder']['fields']
        fields.append(copy.deepcopy(fields[0]))
        with self.assertRaises(build.MapError):
            self.check(entry)

    def test_private_words_and_patterns_are_refused_anywhere(self):
        # Built from fragments, so that this public file does not contain them literally.
        values = [word.lower() for word in PRIVATE] + ['.'.join(['10', '20', '30', '40']), 'tecnico' + '@example.com',
                  'https://github.com/' + 'somotechsrl/altro-progetto', 'pass' + 'word = abc']
        for value in values:
            for path in ('description', 'provenance.notes', 'modbus.source'):
                with self.subTest(value=value, path=path), self.assertRaises(build.MapError):
                    self.check(sample(**{path: f'Rilievo {value} 2026'}))
        # Whole words only, and the public repository itself may be named.
        self.check(sample(description='Esempio di impianti e clienti: https://github.com/somotechsrl/Modbus-Maps'))

    def test_private_words_are_never_printed(self):
        # CI logs of this public repository are public too.
        for word in PRIVATE:
            with self.assertRaises(build.MapError) as raised:
                self.check(sample(description=f'Rilievo {word.lower()} 2026'))
            self.assertNotIn(word.lower(), str(raised.exception).lower())
            with tempfile.TemporaryDirectory() as root:
                (Path(root) / 'note.md').write_text(f'Impianto {word}\n', encoding='utf-8')
                errors = build.scan_repository(Path(root), self.blocked)
            self.assertTrue(errors)
            self.assertNotIn(word.lower(), '\n'.join(errors).lower())

    def test_check_links_are_validated(self):
        quick = sample(name='acme-meter-check')
        self.check(sample(check='acme-meter-check'))
        for value in ('', 'Acme', 'acme-meter', 7):
            with self.subTest(value=value), self.assertRaises(build.MapError):
                self.check(sample(check=value))
        full = sample(check='acme-meter-check')
        self.assertEqual(build.check_links([full, quick]), [])
        self.assertTrue(build.check_links([full]))                                   # missing target
        self.assertTrue(build.check_links([full, dict(quick, check='acme-meter')]))  # chained check
        self.assertTrue(build.check_links([full, dict(quick, status='draft')]))      # not published
        self.assertEqual(json.loads(build.bundle([full, quick]))['maps'][0]['check'], 'acme-meter-check')

    def test_aliases_give_one_definition(self):
        canon = sample(aliases=['acme-old', 'acme-older'])
        self.check(canon)
        for value in ([], ['acme-meter'], ['Acme'], ['acme-old', 'acme-old'], 'acme-old'):
            with self.subTest(value=value), self.assertRaises(build.MapError):
                self.check(sample(aliases=value))
        other = sample(name='acme-other', directory='acme/other')
        self.assertEqual(build.check_links([canon, other]), [])
        self.assertTrue(build.check_links([canon, dict(other, name='acme-old')]))         # alias is a map name
        self.assertTrue(build.check_links([canon, dict(other, aliases=['acme-old'])]))    # alias owned twice
        quick = sample(name='acme-meter-check', aliases=['acme-legacy-check'])
        self.assertTrue(build.check_links([dict(other, check='acme-legacy-check'), quick]))  # check via alias
        maps = json.loads(build.bundle([canon]))['maps']
        self.assertEqual([item['name'] for item in maps], ['acme-meter', 'acme-old', 'acme-older'])
        self.assertEqual(maps[0]['aliases'], ['acme-old', 'acme-older'])
        self.assertEqual((maps[1]['alias_of'], maps[1]['modbus'], maps[1]['directory']),
                         ('acme-meter', canon['modbus'], 'acme/old'))
        self.assertEqual(json.loads(build.bundle([dict(canon, status='draft')]))['maps'], [])

    def test_missing_private_list_is_refused_for_releases(self):
        with self.assertRaises(build.MapError):
            build.load_forbidden(words=Path('/nonexistent/private-words.txt'), require_words=True)

    def test_every_repository_file_is_scanned(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / 'docs').mkdir()
            (Path(root) / 'docs/nota.md').write_text('Visita presso Cliente Prova\n', encoding='utf-8')
            (Path(root) / 'dist').mkdir()
            (Path(root) / 'dist/catalog.json').write_text('.'.join('1000'), encoding='utf-8')
            errors = build.scan_repository(Path(root), self.blocked)
            self.assertEqual(len(errors), 1)
            self.assertTrue(errors[0].startswith('docs/nota.md:1:'))

    def test_registers_parser(self):
        self.assertEqual(build.parse_registers('0 3:2 65535'), [(0, 1), (3, 2), (65535, 1)])
        self.assertEqual(build.parse_registers('65000:536'), [(65000, 536)])

    def test_duplicate_names_across_files_are_refused(self):
        with tempfile.TemporaryDirectory() as root:
            maps = Path(root) / 'maps'
            for family in ('acme', 'acme2'):
                entry = sample(family=family)
                (maps / family).mkdir(parents=True)
                (maps / family / 'acme-meter.json').write_text(build.pretty(entry), encoding='utf-8')
            with self.assertRaises(build.MapError):
                build.validate(maps)

    def test_manifest_without_commit(self):
        manifest = json.loads(build.manifest(build.canonical({'schema_version': 1, 'maps': []})))
        self.assertNotIn('source_commit', manifest)


if __name__ == '__main__':
    unittest.main()
