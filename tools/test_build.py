#!/usr/bin/env python3
"""Tests of the map validation and of the bundle (stdlib unittest).

    python3 -I tools/test_build.py
"""
import contextlib
import copy
import io
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import compatibility  # noqa: E402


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


HUAWEI_V3 = 'huawei-sun2000-modbus-v3-0-i01-doc-2023-01-17'


class RepositoryTest(unittest.TestCase):
    """The maps of the repository are valid and the bundle is deterministic."""

    def test_documented_control_profiles(self):
        maps = {m['name']: m for _, m in build.load_maps()}
        period = next(w for w in maps['seneca-s604']['writes'] if w['name'] == 'demand_period')
        self.assertEqual(period['unit'], 's')
        self.assertEqual(period['factor'], 60)
        self.assertEqual([x['value'] / period['factor'] for x in period['values']], [5, 10, 15, 30, 45, 60])
        for name, regs, kind in [('fronius-dm', [40083], 'signed'),
                                 ('fronius-dm-float', [40091, 40092], 'float_dcba')]:
            for entry in (maps[name], maps[maps[name]['check']]):
                power = next(f for f in entry['decoder']['fields'] if f['name'] == 'power_active')
                self.assertEqual((power['regs'], power['type']), (regs, kind))
        self.assertNotIn('writes', maps['fronius-dm-float'])
        self.assertEqual([w['regs'] for w in maps['fronius-dm']['writes']
                          if w['name'] == 'power_active_limit_percent'], [[40232]])

    def test_audited_measurements(self):
        maps = {m['name']: m for _, m in build.load_maps()}
        for name, field, regs, kind, scale, unit in (
                ('solis-default', 'power_factor', [3059], 'signed', 0.001, None),
                ('abb-pro33', 'power_apparent', [6], 'unsigned', 100, 'VA'),
                ('contrel-elr-1ch', 'x_thd', [264, 265], 'ulong', 0.01, '%'),
                ('weidmuller-stringbox', 'temperature_average', [34], 'signed', 0.1, '°C'),
                ('zucchetti-zcs-0140', 'frequency', [14], 'unsigned', 0.01, 'Hz')):
            for entry in (maps[name], maps[maps[name]['check']]):
                point = next(f for f in entry['decoder']['fields'] if f['name'] == field)
                self.assertEqual((point['regs'], point['type'], point['factor'], point['unit']),
                                 (regs, kind, scale, unit))
        for name in ('weidmuller-stringbox', 'weidmuller-stringbox-16', 'solarlog-modbus'):
            self.assertEqual(maps[name]['reads'][0]['function'], 4)
        channels = maps['tem-sb-16']['decoder']['fields']
        self.assertEqual([f['regs'] for f in channels], [[i] for i in range(16, 32)])
        delta = next(w for w in maps['kostal-piko']['writes'] if w['name'] == 'x_delta_cos_phi_setpoint')
        self.assertEqual([delta[k] / delta['factor'] for k in ('min', 'max')], [-26214, 26214])

    def test_documented_register_mappings(self):
        maps = {m['name']: m for _, m in build.load_maps()}
        vocabulary = build.load_vocabulary()
        for name, key, start, kind, scale in (
                ('contrel-emm-4l', 'energy_apparent_total', 401, 'ulong', 100),
                ('contrel-emm-simplified', 'power_apparent_l3', 4140, 'ulong', 1),
                ('seneca-s604', 'energy_apparent_import_total', 1148, 'uint64', 0.1),
                ('seneca-s604', 'energy_reactive_net_total', 1240, 'int64', 0.1),
                ('socomec-countis', 'energy_active_import_partial', 50780, 'ulong', 1000),
                (HUAWEI_V3, 'energy_active_yesterday', 32162, 'ulong', 10),
                (HUAWEI_V3, 'energy_dc_mppt_2_total', 32214, 'ulong', 10),
                (HUAWEI_V3, 'status_string_8', 32307, 'unsigned', 1)):
            with self.subTest(name=name, key=key):
                field = next(x for x in maps[name]['decoder']['fields'] if x['name'] == key)
                self.assertEqual(field['regs'], list(range(start, start + build.TYPES[kind])))
                self.assertEqual((field['type'], field['factor'], field['unit']),
                                 (kind, scale, vocabulary.unit(key)))
        v3 = maps[HUAWEI_V3]
        self.assertNotIn('writes', v3)
        self.assertNotIn(32269, {r for f in v3['decoder']['fields'] for r in f['regs']})
        for name in ('seneca-s604', HUAWEI_V3):
            entry = maps[name]
            expected = {r for start, count in build.parse_registers(entry['reads'][0]['registers'])
                        for r in range(start, start + count)}
            self.assertEqual({r for f in entry['decoder']['fields'] for r in f['regs']}, expected)

    def test_opentherm_coils_are_v2_only(self):
        entries = [m for _, m in build.load_maps() if m['name'] in ('setecna-mbotg', 'setecna-mbotg-check')]
        self.assertEqual(len(entries), 2)
        names = ['alarm_active', 'heating_active', 'domestic_hot_water_active', 'flame_active']
        for item in json.loads(build.bundle_v2(entries))['maps']:
            self.assertEqual(item['reads'], [{'function': 1, 'registers': '0:4'}])
            self.assertEqual([(f['name'], f['regs'], f['type']) for f in item['decoder']['fields']],
                             [(key, [i], 'bool') for i, key in enumerate(names)])
        for item in json.loads(build.bundle(entries))['maps']:
            self.assertNotIn('decoder', item['modbus'])

    def test_huawei_profiles(self):
        maps = {m['name']: m for _, m in build.load_maps()}
        expected = {
            'huawei-default': 'huawei-sun2000-modbus-i02-doc-2021-08-12',
            'huawei-default-2023': 'huawei-sun2000-modbus-i05-doc-2023-02-16',
            'huawei-minimal-2023': 'huawei-sun2000-modbus-i05-doc-2023-02-16-minimal',
            'huawei-sun2000-v3': HUAWEI_V3,
        }
        for bundle in (build.bundle, build.bundle_v2):
            items = json.loads(bundle(list(maps.values())))['maps']
            aliases = {a: m['name'] for m in items for a in m.get('aliases', [])}
            self.assertTrue(expected.keys().isdisjoint(m['name'] for m in items))
            for alias, name in expected.items():
                self.assertEqual(aliases.get(alias), name)

        i02, i05, minimal, v3 = (maps[n] for n in expected.values())
        legacy = maps['huawei-sun2000-v200r002-doc-2017-04-27']
        mb = maps['huawei-sun2000mb-v200r023c10-doc-2024-02-01']
        self.assertEqual([len(m.get('writes', [])) for m in
                          (i02, i05, minimal, v3, legacy, mb)], [17, 19, 19, 0, 0, 0])
        self.assertNotEqual(legacy['check'], i05['check'])

        def by_start(m):
            return {f['regs'][0]: f for f in m['decoder']['fields']}

        early, late = by_start(i02), by_start(i05)
        self.assertEqual(set(early) - set(late), {30015, 30025})
        for reg, field in late.items():
            self.assertEqual(early[reg], field)
        for i in range(1, 9):
            self.assertEqual(late[32014 + 2*i]['name'], f'voltage_dc_string_{i}')
            self.assertEqual(late[32015 + 2*i]['name'], f'current_dc_string_{i}')
        self.assertEqual(by_start(minimal)[37119]['name'], 'energy_grid_export_total')
        self.assertEqual(by_start(minimal)[37121]['name'], 'energy_grid_import_total')
        self.assertNotIn('32262', i02['reads'][0]['registers'])
        for reg, old, new in [(32262, 'voltage_dc_string_1', 'alarm_external_power_8'),
                              (32306, 'energy_active_total', 'status_string_7')]:
            self.assertEqual(by_start(legacy)[reg]['name'], old)
            self.assertEqual(by_start(v3)[reg]['name'], new)
        self.assertEqual(by_start(legacy)[32290]['name'], 'power_active')
        self.assertEqual(late[32080]['name'], 'power_active')

    def test_all_maps_are_valid(self):
        maps = build.validate()
        self.assertEqual(len({entry['name'] for entry in maps}), len(maps))

    def test_bundle_is_deterministic_and_matches_manifest(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            build.build(Path(first), 'abcdef1')
            build.build(Path(second), 'abcdef1')
            for name in ('catalog.json', 'manifest.json', 'catalog-v2.json', 'manifest-v2.json', 'map-versions.json'):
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


class CompatibilityTest(unittest.TestCase):
    def compare(self, before, after, pack=build.bundle_v2):
        return compatibility.compare(json.loads(pack(before)), json.loads(pack(after)))['changes']

    def test_exact_revision_and_alias_lookup(self):
        for pack in (build.bundle, build.bundle_v2):
            doc = json.loads(pack([sample(aliases=['former'])]))
            info = compatibility.index(doc)
            entry = doc['maps'][0]
            key = info['versions'][entry['name']]
            self.assertEqual(key, hashlib.sha256(build.canonical(entry)).hexdigest())
            self.assertIs(compatibility.resolve(doc, 'former', key), entry)
            self.assertIs(compatibility.resolve(doc, entry['name']), entry)
            snapshot = copy.deepcopy(doc)
            entry['description'] += ' updated'
            pinned = compatibility.resolve(doc, 'former', key, history=[snapshot])
            self.assertEqual(pinned, snapshot['maps'][0])
            self.assertIs(compatibility.resolve(doc, 'former', history=[snapshot]), entry)
            with self.assertRaises(KeyError):
                compatibility.resolve(doc, 'former', key)
            with self.assertRaises(KeyError):
                compatibility.resolve(doc, 'unknown')

    def test_additions_and_identity(self):
        old = sample()
        new = copy.deepcopy(old)
        new['decoder']['fields'].append(dict(new['decoder']['fields'][0], name='v2', regs=[4098, 4099]))
        for pack in (build.bundle, build.bundle_v2):
            self.assertEqual(self.compare([old], [old], pack), [])
            result = self.compare([old], [new, sample(name='second')], pack)
            self.assertEqual([x['level'] for x in result], ['green', 'green'])
            self.assertEqual(result[0]['reasons'], ['added:v2'])
            self.assertEqual([x['blocks_release'] for x in result], [True, False])

    def test_rename_alias_loss_and_merge(self):
        old = sample(aliases=['former'])
        renamed = sample(name='next', aliases=['acme-meter', 'former'])
        result = self.compare([old], [renamed])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['level'], 'yellow')
        self.assertIn('rename', result[0]['reasons'])
        renamed['aliases'].remove('former')
        self.assertIn('lost_alias:former', self.compare([old], [renamed])[0]['reasons'])
        result = self.compare([sample(), sample(name='next')], [renamed])
        self.assertEqual([x['level'] for x in result], ['red', 'red'])
        self.assertEqual(self.compare([old], [])[0]['level'], 'red')

    def test_operational_changes(self):
        for key, value in [('name', 'renamed'), ('regs', [4098, 4099]), ('unit', 'A'),
                           ('type', 'slong'), ('factor', 1)]:
            for pack in (build.bundle, build.bundle_v2):
                new = sample(**{'decoder.fields.0.' + key: value})
                self.assertEqual(self.compare([sample()], [new], pack)[0]['level'], 'red')
        for change in [{'reads.0.function': 4}, {'check': 'new-check'}, {'writes': [{'name': 'set'}]},
                       {'decoder.layout': {'type': 'new'}}]:
            self.assertEqual(self.compare([sample()], [sample(**change)])[0]['level'], 'red')
        multi = sample()
        multi['reads'].append({'function': 4, 'registers': '1'})
        self.assertEqual(self.compare([sample()], [multi], build.bundle)[0]['reasons'], ['missing'])

    def test_vocabulary_changes(self):
        doc = json.loads(build.bundle_v2([]))
        changed = copy.deepcopy(doc)
        changed['vocabulary']['fields'][0]['unit'] = 'changed'
        self.assertEqual(compatibility.compare(doc, changed)['changes'][0]['level'], 'red')

    def test_release_stops_before_writing(self):
        previous = build.catalogs([sample()])
        ref = patch.object(build, 'baseline', return_value=('tag', 'abcdef1', previous))
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), ref as baseline:
            out = Path(tmp) / 'dist'
            for new in [sample(name='new', aliases=['acme-meter']), sample(description='updated'),
                        sample(**{'decoder.fields.0.factor': 1})]:
                with patch.object(build, 'validate', return_value=[new]):
                    with self.assertRaisesRegex(build.MapError, 'release bloccata'):
                        build.build(out, require_words=True)
                    self.assertFalse(out.exists())
                    baseline.assert_called_with('latest')
            with patch.object(build, 'validate', return_value=[sample()]):
                build.build(out, require_words=True)
                for name, payload in previous.items():
                    self.assertEqual((out / 'history' / 'abcdef1' / name).read_bytes(), payload)
                    self.assertEqual((out / name).read_bytes(), payload)
                self.assertEqual(json.loads((out / 'compatibility.json').read_bytes())
                                 ['catalogs']['catalog.json']['changes'], [])


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.blocked = forbidden()

    def check(self, entry):
        build.validate_map(entry, self.blocked)

    def test_numeric_fields_must_have_finite_nonzero_scale(self):
        for factor in (0, float('nan'), float('inf'), -float('inf')):
            with self.subTest(factor=factor), self.assertRaises(build.MapError):
                self.check(sample(**{'decoder.fields.0.factor': factor}))

    def test_duplicate_json_keys_are_rejected_before_formatting(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / 'acme'
            folder.mkdir()
            (folder / 'bad.json').write_text('{"decoder":{"fields":[],"fields":[]}}')
            with self.assertRaisesRegex(build.MapError, 'duplicata'):
                build.load_maps(Path(root))

    def test_checks_compare_fields_and_allow_separate_identity(self):
        full = sample(check='quick')
        quick = sample(name='quick', role='check')
        for change in (dict(factor=1), dict(unit='%'), dict(type='long'),
                       dict(regs=[4097, 4096]), dict(name='other')):
            bad = copy.deepcopy(quick)
            bad['decoder']['fields'][0].update(change)
            with self.subTest(change=change):
                self.assertTrue(build.check_links([full, bad]))
        other = sample(name='quick', role='check', **{'reads.0.function': 4})
        self.assertTrue(build.check_links([full, other]))
        quick['decoder']['fields'][0].update(name='identity', regs=[4098, 4099])
        self.assertFalse(build.check_links([full, quick]))
        quick['decoder']['fields'][0].update(name='v', regs=[4096, 4097], type='slong')
        full['decoder']['fields'][0]['type'] = 'long'
        self.assertFalse(build.check_links([full, quick]))

    def test_quick_check_is_one_read_only_request(self):
        for change in ({'reads.0.registers': '4096:2 4098:2'}, {'reads.0.registers': '4096:126'},
                       {'reads.0.extent': 'auto'}, {'writes': []}):
            with self.subTest(change=change), self.assertRaisesRegex(build.MapError, 'check'):
                self.check(sample(role='check', **change))

    def test_shared_fields_and_raw_blocks_require_exact_declarations(self):
        with self.assertRaisesRegex(build.MapError, 'sovrapposti'):
            self.check(sample(**{'reads.0.registers': '4096:4 4099:2'}))
        entry = sample()
        fields = entry['decoder']['fields']
        fields.append(dict(fields[0], name='v2'))
        with self.assertRaisesRegex(build.MapError, 'shared_fields'):
            self.check(entry)
        entry['provenance']['shared_fields'] = [['v', 'v2']]
        self.check(entry)
        self.assertNotIn('shared_fields', build.bundle_v2([entry]).decode())
        for change in (dict(regs=[4097, 4098]), dict(unit='A'), dict(factor=1)):
            fields[1] = dict(fields[0], name='v2', **change)
            with self.assertRaisesRegex(build.MapError, 'incompatibile'):
                self.check(entry)
        entry = sample(**{'reads.0.registers': '4096:4 4100:3'})
        with self.assertRaisesRegex(build.MapError, 'raw_blocks'):
            self.check(entry)
        entry['provenance']['raw_blocks'] = [{'function': 3, 'registers': '4100:3'}]
        self.check(entry)
        entry['reads'][0]['registers'] = '4096:4'
        with self.assertRaisesRegex(build.MapError, 'raw_blocks'):
            self.check(entry)

    def test_scaled_writes_and_register_spaces(self):
        w = dict(name='period', function=16, regs=[1, 2], type='ulong', factor=60, unit='s',
                 description='Integration', values=[dict(value=300, label='5 min')])
        coil = dict(name='reset', function=5, regs=[2], type='bool', factor=1, unit=None,
                    description='Reset')
        build.validate_writes([w, coil])
        build.validate_writes([dict(w, factor=0.1, min=0.3)])
        for bad in (dict(w, values=[dict(value=5, label='5 min')]), dict(w, min=360),
                    dict(w, max=240), dict(w, min=-60), dict(w, max=2**32 * 60),
                    dict(w, factor=float('inf')), dict(coil, max=2)):
            with self.subTest(bad=bad), self.assertRaises(build.MapError):
                build.validate_writes([bad])
        with self.assertRaisesRegex(build.MapError, 'sovrapposte'):
            build.validate_writes([w, dict(coil, function=6, type='unsigned')])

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
