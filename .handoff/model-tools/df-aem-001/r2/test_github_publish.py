"""AEM publisher and inventory negative controls using synthetic Git Data responses."""
import json
from pathlib import Path
import runpy
import unittest

here = Path(__file__).parent
p = runpy.run_path(str(here / "github_publish.py"))
i = runpy.run_path(str(here / "github_inventory.py"))
FILES, REF, UPDATE, TARGET, Hold, publish, blob_id = (p[k] for k in (
    'FILES', 'REF', 'UPDATE', 'TARGET', 'Hold', 'publish', 'blob_id'))
BASE, T1, T2, NEW, SIDE = ('1'*40, '2'*40, '3'*40, '4'*40, '5'*40)
DATA = {FILES[0]: b'# Index\n', FILES[1]: b'{"sources": []}\n'}

def entry(path, digest, mode='100644', kind='blob'):
    return dict(path=path, sha=digest, mode=mode, type=kind)

class API:
    def __init__(self):
        self.sent = []
        self.head = BASE
        self.trees = {T1: {'README.md': entry('README.md', SIDE)}}
        self.commits = {BASE: T1}
        self.race = self.truncated = self.injection = self.bad_readback = False

    def __call__(self, method, path, payload=None):
        self.sent.append((method, path, payload))
        if method == 'GET' and path == REF:
            return {'ref': 'refs/heads/' + TARGET, 'object': {'type': 'commit', 'sha': self.head}}
        if method == 'GET' and path.startswith('/git/commits/'):
            commit = path.rsplit('/', 1)[1]
            return {'sha': commit, 'tree': {'sha': self.commits[commit]}}
        if method == 'GET' and path.startswith('/git/trees/'):
            tree = path.rsplit('/', 1)[1]
            return {'sha': tree, 'truncated': self.truncated, 'tree': list(self.trees[tree].values())}
        if method == 'POST' and path == '/git/trees':
            self.trees[T2] = self.trees[payload['base_tree']].copy()
            for row in payload['tree']:
                self.trees[T2][row['path']] = entry(row['path'], blob_id(row['content'].encode()))
            if self.injection:
                self.trees[T2].pop('README.md')
            return {'sha': T2}
        if method == 'POST' and path == '/git/commits':
            assert payload['parents'] == [self.head]
            self.commits[NEW] = payload['tree']
            return {'sha': NEW}
        if method == 'PATCH' and path == UPDATE:
            if self.race:
                raise Hold('non-fast-forward')
            assert payload == {'sha': NEW, 'force': False}
            self.head = SIDE if self.bad_readback else NEW
            return {'object': {'sha': self.head}}
        raise AssertionError((method, path, payload))

    def writes(self):
        return [(method, path) for method, path, _ in self.sent if method != 'GET']

class TestPublish(unittest.TestCase):
    def setUp(self):
        self.api = API()

    def test_first_publication_and_stable_second_observation(self):
        self.assertEqual(publish(self.api, DATA, lambda: True), ('updated', NEW))
        self.assertEqual(set(self.api.trees[T2]), {'README.md', *FILES})
        self.assertEqual(self.api.writes(), [('POST', '/git/trees'), ('POST', '/git/commits'), ('PATCH', UPDATE)])
        self.api.sent.clear()
        self.assertEqual(publish(self.api, DATA, lambda: True), ('unchanged', NEW))
        self.assertEqual(self.api.writes(), [])

    def test_only_changed_file_written(self):
        self.api.trees[T1][FILES[0]] = entry(FILES[0], blob_id(DATA[FILES[0]]))
        publish(self.api, DATA, lambda: True)
        payload = next(item[2] for item in self.api.sent if item[:2] == ('POST', '/git/trees'))
        self.assertEqual([x['path'] for x in payload['tree']], [FILES[1]])

    def test_extra_generated_path_rejected(self):
        with self.assertRaises(Hold):
            publish(self.api, {**DATA, 'README.md': b'override'}, lambda: True)
        self.assertEqual(self.api.sent, [])

    def test_file_type_rejected(self):
        self.api.trees[T1][FILES[0]] = entry(FILES[0], SIDE, mode='120000')
        with self.assertRaises(Hold):
            publish(self.api, DATA, lambda: True)
        self.assertEqual(self.api.writes(), [])

    def test_truncated_tree_rejected(self):
        self.api.truncated = True
        with self.assertRaises(Hold):
            publish(self.api, DATA, lambda: True)
        self.assertEqual(self.api.writes(), [])

    def test_normalized_snapshot_changed_before_writes(self):
        with self.assertRaises(Hold):
            publish(self.api, DATA, lambda: False)
        self.assertEqual(self.api.writes(), [])

    def test_second_source_check_fails_without_ref_update(self):
        answers = iter((True, False))
        with self.assertRaises(Hold):
            publish(self.api, DATA, lambda: next(answers))
        self.assertEqual(self.api.head, BASE)
        self.assertNotIn(('PATCH', UPDATE), self.api.writes())

    def test_unrelated_tree_changes_fail(self):
        self.api.injection = True
        with self.assertRaises(Hold):
            publish(self.api, DATA, lambda: True)
        self.assertEqual(self.api.writes(), [('POST', '/git/trees')])

    def test_nonfastforward_never_retried(self):
        self.api.race = True
        with self.assertRaises(Hold):
            publish(self.api, DATA, lambda: True)
        self.assertEqual(self.api.writes().count(('PATCH', UPDATE)), 1)

    def test_unverified_write_never_retried(self):
        self.api.bad_readback = True
        with self.assertRaises(Hold):
            publish(self.api, DATA, lambda: True)
        self.assertEqual(self.api.writes().count(('PATCH', UPDATE)), 1)

class TestInventory(unittest.TestCase):
    def test_sources_match(self):
        self.assertEqual(set(p['SOURCES']), {b[0] for b in i['BRANCHES']})
        self.assertNotIn(TARGET, p['SOURCES'])
        self.assertEqual(p['FILES'], i['FILES'])

    def test_known_and_changed_evidence(self):
        heads = {b[0]: BASE for b in i['BRANCHES']}
        token = b"100644 blob " + b"7"*40 + b"\tREADME.md\0"
        results = i['_inventory'](heads, lambda _: token)
        w06 = next(r for r in results['branches'] if r['branch'] == 'w06-r1')
        self.assertEqual(w06['curated_paths'][0]['status'], 'changed_not_curated')
        self.assertIsNone(w06['curated_paths'][0]['url'])
        self.assertFalse(results['acceptance_evaluated'])

    def test_unregistered_paths_remain_private(self):
        heads = {b[0]: BASE for b in i['BRANCHES']}
        token = b"100644 blob " + b"7"*40 + b"\tunlisted-test-path\0"
        report = i['_inventory'](heads, lambda _: token)
        first = i['_files'](report)
        self.assertEqual(first, i['_files'](report))
        self.assertFalse(any(b'unlisted-test-path' in data for data in first.values()))

    def test_incomplete_or_duplicate_tree_rejected(self):
        token = b"100644 blob " + b"7"*40 + b"\tREADME.md\0"
        for raw in (token[:-1], token * 2):
            with self.assertRaises(ValueError):
                i['_tree'](raw, ['README.md'])

    def test_chat_navigation_does_not_claim_missing_or_nonregular_snapshot(self):
        heads = {b[0]: BASE for b in i['BRANCHES']}
        heads['dev-handoff'] = T2
        data = (b"100644 blob " + b"7"*40 + b"\t.handoff/STATE.json\0"
                + b"120000 blob " + b"8"*40 + b"\t.handoff/NEXT_TASK.json\0"
                + b"100644 blob " + b"9"*40 + b"\tprivate-test-path\0")
        report = i['_inventory'](heads, lambda sha: data if sha == T2 else b"")
        nav = report['navigation']
        by_id = {r['id']:r for r in nav['refs']}
        self.assertEqual(nav['snapshot_commit'], T2)
        self.assertEqual(by_id['state']['snapshot_blob'], '7'*40)
        self.assertEqual(by_id['next_task']['snapshot_status'], 'wrong_object_type')
        self.assertIsNone(by_id['next_task']['snapshot_url'])
        self.assertEqual(by_id['governance']['snapshot_status'], 'absent_at_pin')
        self.assertNotIn('history_census', by_id)
        self.assertTrue(by_id['state']['live_url'].endswith('/dev-handoff/.handoff/STATE.json'))
        output = i['_files'](report)
        self.assertLess(output[FILES[0]].index(b'Chat Instant'), output[FILES[0]].index(b'|'))
        self.assertFalse(any(b'private-test-path' in x for x in output.values()))
        self.assertFalse(report['payload_bytes_read'])
        self.assertFalse(report['acceptance_evaluated'])

    def test_archive_census_is_optional_observed_metadata(self):
        heads = {b[0]: BASE for b in i['BRANCHES']}
        path = '.handoff/checkpoints/DF-AEM-REPOSITORY-RETRIEVAL-001/README.md'
        raw = b"100644 blob " + b"7"*40 + b"\t" + path.encode() + b"\0"
        report = i['_inventory'](heads, lambda _: raw)
        census = report['navigation']['refs'][-1]
        self.assertEqual(census['id'], 'history_census')
        self.assertIsNone(census['live_url'])
        self.assertTrue(census['snapshot_url'].endswith('/' + BASE + '/' + path))

    def test_required_ref_absent(self):
        with self.assertRaises(ValueError):
            i['_heads'](b"refs/remotes/origin/main\0" + b"1"*40)

if __name__ == '__main__':
    unittest.main()