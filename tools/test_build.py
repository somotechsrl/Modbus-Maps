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
        'source': 'Manuale M1',
        'reads': [{'function': 3, 'registers': '4096:4'}],
        'decoder': {'kind': 'meter', 'fields': [
            {'name': 'v', 'regs': [4096, 4097], 'type': 'ulong', 'factor': 0.1, 'unit': 'V'}]},
        'provenance': {'sources': [{'project': 'Test', 'path': 'x.json', 'commit': 'abcdef1'}],
                       'documents': [], 'verification': 'documento'},
    }
    for path, value in changes.items():
        target = entry
        *parents, key = path.split('.')
        for parent in parents:
            target = target[int(parent)] if parent.isdigit() else target[parent]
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
            for name in ('catalog.json', 'manifest.json', 'catalog-v2.json', 'manifest-v2.json'):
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
        self.assertTrue(all(set(build.PACKAGE_KEYS) <= set(item) <= set(build.PACKAGE_KEYS) | set(build.V1_OPTIONAL_KEYS)
                            for item in document['maps']))
        # One definition per map: former names only as aliases, never as entries.
        aliases = [alias for item in document['maps'] for alias in item.get('aliases', [])]
        self.assertEqual(len(aliases), len(set(aliases)))
        self.assertFalse(set(aliases) & {item['name'] for item in document['maps']})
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

    def test_v2_bundle_has_every_published_map(self):
        maps = build.validate()
        document = json.loads(build.bundle_v2(maps))
        self.assertEqual(document['schema_version'], 2)
        published = sorted(entry['name'] for entry in maps if entry['status'] in build.PUBLISHED)
        self.assertEqual([item['name'] for item in document['maps']], published)
        self.assertTrue(all(set(item) <= set(build.V2_PACKAGE_KEYS) and item['reads'] for item in document['maps']))
        v1 = {item['name'] for item in json.loads(build.bundle(maps))['maps']}
        self.assertEqual(v1, set(published) - set(build.v1_excluded(maps)))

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
            'funzione di scrittura': sample(**{'reads.0.function': 6}),
            'blocco vuoto': sample(**{'reads.0.registers': '4096:0'}),
            'fuori intervallo': sample(**{'reads.0.registers': '65535:2'}),
            'sintassi': sample(**{'reads.0.registers': '4096-4'}),
            'spazi doppi': sample(**{'reads.0.registers': '4096:4  4100'}),
            'zero iniziale': sample(**{'reads.0.registers': '04096:4'}),
            'chiave sconosciuta': sample(**{'reads.0.word_order': 'big'}),
            'chiave decoder': sample(**{'decoder.layout': {}}),
            'extent': sample(**{'reads.0.extent': 'full'}),
            'status': sample(status='executable'),
            'senza letture': sample(reads=[]),
            'funzione ripetuta': sample(reads=[{'function': 3, 'registers': '4096:4'}, {'function': 3, 'registers': '0'}]),
            'chiave modbus v1': sample(modbus={'function': 3, 'registers': '0'}),
            'verifica': sample(**{'provenance.verification': 'forse'}),
            'senza fonti': sample(**{'provenance.sources': []}),
        }
        for label, entry in cases.items():
            with self.subTest(label), self.assertRaises(build.MapError):
                self.check(entry)

    def test_invalid_fields_are_refused(self):
        good = sample()['decoder']['fields'][0]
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
            entry['decoder']['fields'] = [field]
            with self.subTest(label), self.assertRaises(build.MapError):
                self.check(entry)

    def test_duplicate_field_names_are_refused(self):
        entry = sample()
        fields = entry['decoder']['fields']
        fields.append(copy.deepcopy(fields[0]))
        with self.assertRaises(build.MapError):
            self.check(entry)

    def test_private_words_and_patterns_are_refused_anywhere(self):
        # Built from fragments, so that this public file does not contain them literally.
        values = [word.lower() for word in PRIVATE] + ['.'.join(['10', '20', '30', '40']), 'tecnico' + '@example.com',
                  'https://github.com/' + 'somotechsrl/altro-progetto', 'pass' + 'word = abc']
        for value in values:
            for path in ('description', 'provenance.notes', 'source'):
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
        quick = sample(name='acme-meter-check', role='check')
        self.check(quick)
        for bad in (dict(quick, role='quick'), dict(quick, check='acme-meter')):
            with self.subTest(bad=bad), self.assertRaises(build.MapError):
                self.check(bad)
        self.check(sample(check='acme-meter-check'))
        for value in ('', 'Acme', 'acme-meter', 7):
            with self.subTest(value=value), self.assertRaises(build.MapError):
                self.check(sample(check=value))
        full = sample(check='acme-meter-check')
        self.assertEqual(build.check_links([full, quick]), [])
        self.assertTrue(build.check_links([full]))                                   # missing target
        self.assertTrue(build.check_links([full, dict(quick, check='acme-meter')]))  # chained check
        self.assertTrue(build.check_links([full, dict(quick, status='draft')]))      # not published
        unmarked = {key: value for key, value in quick.items() if key != 'role'}
        self.assertTrue(build.check_links([full, unmarked]))                         # target without role
        self.assertTrue(build.check_links([quick]))                                  # role without referrer
        self.assertEqual(json.loads(build.bundle([full, quick]))['maps'][0]['check'], 'acme-meter-check')
        self.assertNotIn('role', json.loads(build.bundle([full, quick]))['maps'][1])  # v1 unchanged
        self.assertEqual(json.loads(build.bundle_v2([full, quick]))['maps'][1]['role'], 'check')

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
        quick = sample(name='acme-meter-check', role='check', aliases=['acme-legacy-check'])
        self.assertTrue(build.check_links([dict(other, check='acme-legacy-check'), quick]))  # check via alias
        maps = json.loads(build.bundle([canon]))['maps']
        self.assertEqual([(item['name'], item['aliases']) for item in maps], [('acme-meter', ['acme-old', 'acme-older'])])
        self.assertEqual(json.loads(build.bundle([dict(canon, status='draft')]))['maps'], [])

    def test_vocabulary_english_set(self):
        english = build.check_translation(build.load_vocabulary())
        self.assertEqual(english.document['language'], 'en')
        self.assertEqual(english.unit('voltage_l1_l2'), 'V')
        broken = json.loads(build.VOCABULARY_EN.read_text(encoding='utf-8'))
        broken['fields'][0]['unit'] = 'kW'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'fields_en.json'
            path.write_text(json.dumps(broken), encoding='utf-8')
            with self.assertRaises(build.MapError):
                build.check_translation(build.load_vocabulary(), path)

    def test_vocabulary(self):
        vocabulary = build.load_vocabulary()
        self.assertEqual(vocabulary.unit('power_active'), 'W')
        self.assertEqual(vocabulary.unit('voltage_l1_l2'), 'V')
        self.assertEqual(vocabulary.unit('current_dc_string_12'), 'A')
        self.assertIsNone(vocabulary.unit('power_active_sf'))
        self.assertEqual(vocabulary.unit('energy_active_total_unit_2'), 'Wh')
        self.assertIs(vocabulary.unit('x_vendor_word'), ...)
        for name in ('Pac', 'active_power', 'current_dc_string_0', 'current_dc_string_01', 'nonsense_sf', 'x_'):
            with self.subTest(name=name), self.assertRaises(KeyError):
                vocabulary.unit(name)
        good = sample(**{'decoder.fields': [{'name': 'voltage_l1', 'regs': [4096, 4097], 'type': 'ulong',
                                             'factor': 0.1, 'unit': 'V'}]})
        build.validate_map(good, self.blocked, vocabulary=vocabulary)
        for field in ({'name': 'v', 'unit': 'V'}, {'name': 'voltage_l1', 'unit': 'kV'}, {'name': 'power_active', 'unit': 'kW'}):
            bad = copy.deepcopy(good)
            bad['decoder']['fields'][0].update(field)
            with self.subTest(field=field), self.assertRaises(build.MapError):
                build.validate_map(bad, self.blocked, vocabulary=vocabulary)
        vendor = copy.deepcopy(good)
        vendor['decoder']['fields'][0].update(name='x_raw_word', unit='kV')
        build.validate_map(vendor, self.blocked, vocabulary=vocabulary)
        self.assertEqual(json.loads(build.bundle_v2([good]))['vocabulary'], vocabulary.document)
        self.assertNotIn('vocabulary', json.loads(build.bundle([good])))
        self.assertEqual(vocabulary.write_unit('power_active_limit_percent'), '%')
        self.assertIsNone(vocabulary.write_unit('baud_rate_port_2'))
        self.assertIs(vocabulary.write_unit('x_led_mode'), ...)
        with self.assertRaises(KeyError):
            vocabulary.write_unit('active_power_limit')
        limit = {'name': 'power_active_limit_percent', 'function': 6, 'regs': [40], 'type': 'unsigned', 'factor': 0.1,
                 'unit': '%', 'description': 'Limite'}
        build.validate_writes([limit], vocabulary)
        for change in ({'name': 'active_power_limit'}, {'unit': 'W'}):
            with self.subTest(change=change), self.assertRaises(build.MapError):
                build.validate_writes([dict(limit, **change)], vocabulary)

    def test_layout_decoder(self):
        field = lambda name, offset: {'name': name, 'regs': [offset, offset + 1], 'type': 'float_abcd', 'factor': 1, 'unit': None}
        entry = sample(reads=[{'function': 3, 'registers': '0:2000', 'extent': 'auto'}], decoder={
            'kind': 'gateway',
            'layout': {'type': 'acme-area', 'inverters': ['inv'], 'tail': ['meter'], 'anchor': 'meter'},
            'blocks': {'inv': {'kind': 'inverter', 'description': 'Inverter', 'size': 4,
                               'fields': [field('status_1', 0), field('status_2', 2)]},
                       'meter': {'kind': 'meter', 'description': 'Contatore', 'size': 2,
                                 'signature': {'bus_address': [1, 247]}, 'fields': [field('bus_address', 0)]}}})
        self.check(entry)
        build.validate_map(entry, self.blocked, vocabulary=build.load_vocabulary())
        self.assertEqual(json.loads(build.bundle([entry]))['maps'], [])     # extension: v2 only
        self.assertEqual(build.v1_excluded([entry]), ['acme-meter'])
        self.assertEqual(json.loads(build.bundle_v2([entry]))['maps'][0]['decoder']['layout']['anchor'], 'meter')
        for path, value in (('decoder.blocks.inv.fields.1.regs', [3, 4]),       # beyond the block size
                            ('decoder.blocks.inv.fields.1.regs', [1, 2]),       # overlapping fields
                            ('decoder.layout.anchor', 'inv'),                   # anchor without signature
                            ('decoder.layout.tail', ['meter', 'inv']),          # block named twice
                            ('decoder.blocks.meter.signature', {'missing': [0, 1]}),
                            ('decoder.fields', [field('v', 0)]),                # layout and fields together
                            ('reads', [{'function': 3, 'registers': '0:10'}, {'function': 1, 'registers': '0:8'}])):
            bad = copy.deepcopy(entry)
            target = bad
            *parents, key = path.split('.')
            for parent in parents:
                target = target[int(parent)] if parent.isdigit() else target[parent]
            target[key] = value
            with self.subTest(path=path), self.assertRaises(build.MapError):
                self.check(bad)

    def test_several_reads(self):
        entry = sample(reads=[{'function': 3, 'registers': '4096:4'}, {'function': 1, 'registers': '0:8'}])
        with self.assertRaises(build.MapError):            # field without function, several reads
            self.check(entry)
        entry['decoder']['fields'][0]['function'] = 3
        entry['decoder']['fields'].append({'name': 'relay_1', 'function': 1, 'regs': [0], 'type': 'bool',
                                           'factor': 1, 'unit': None})
        self.check(entry)
        for field in ({'name': 'x', 'function': 1, 'regs': [0], 'type': 'unsigned', 'factor': 1, 'unit': None},
                      {'name': 'x', 'function': 1, 'regs': [9], 'type': 'bool', 'factor': 1, 'unit': None},
                      {'name': 'x', 'function': 4, 'regs': [0], 'type': 'unsigned', 'factor': 1, 'unit': None},
                      {'name': 'x', 'function': 3, 'regs': [4096], 'type': 'bool', 'factor': 1, 'unit': None}):
            bad = copy.deepcopy(entry)
            bad['decoder']['fields'].append(field)
            with self.subTest(field=field), self.assertRaises(build.MapError):
                self.check(bad)
        self.assertEqual(json.loads(build.bundle([entry]))['maps'], [])     # not expressible in v1
        self.assertEqual(build.v1_excluded([entry]), ['acme-meter'])
        self.assertEqual(json.loads(build.bundle_v2([entry]))['maps'][0]['reads'], entry['reads'])
        single = sample()
        single['decoder']['fields'][0]['function'] = 3
        self.check(single)
        modbus = json.loads(build.bundle([single]))['maps'][0]['modbus']
        self.assertEqual(modbus['decoder']['fields'][0], {'name': 'v', 'regs': [4096, 4097], 'type': 'ulong',
                                                          'factor': 0.1, 'unit': 'V'})
        self.assertEqual((modbus['function'], modbus['registers'], modbus['source']), (3, '4096:4', 'Manuale M1'))

    def test_writes_are_validated_and_published(self):
        limit = {'name': 'power_limit', 'function': 6, 'regs': [40], 'type': 'unsigned', 'factor': 0.1,
                 'unit': '%', 'min': 0, 'max': 100, 'persistent': False, 'description': 'Limite di potenza attiva'}
        mode = {'name': 'mode', 'function': 16, 'regs': [41, 42], 'type': 'ulong', 'factor': 1, 'unit': None,
                'values': [{'value': 0, 'label': 'off'}, {'value': 1, 'label': 'on'}], 'description': 'Modo'}
        reset = {'name': 'reset', 'function': 5, 'regs': [3], 'type': 'bool', 'factor': 1, 'unit': None,
                 'description': 'Azzeramento contatori'}
        entry = sample(writes=[limit, mode, reset])
        self.check(entry)
        bad = [[], [limit, limit], [dict(limit, function=3)], [dict(limit, regs=[40, 41])],
               [dict(mode, regs=[41, 43])], [dict(mode, type='unsigned')], [dict(reset, type='unsigned')],
               [dict(limit, min=5, max=1)], [dict(limit, factor=0)], [dict(limit, persistent='no')],
               [dict(mode, values=[{'value': 0, 'label': 'a'}, {'value': 0, 'label': 'b'}])],
               [{k: v for k, v in limit.items() if k != 'description'}], [dict(limit, extra=1)]]
        for writes in bad:
            with self.subTest(writes=writes), self.assertRaises(build.MapError):
                self.check(sample(writes=writes))
        maps = json.loads(build.bundle([entry]))['maps']
        self.assertNotIn('writes', maps[0]['modbus'])
        self.assertNotIn('writes', maps[0])
        self.assertEqual(json.loads(build.bundle_v2([entry]))['maps'][0]['writes'], [limit, mode, reset])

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
