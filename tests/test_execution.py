import tempfile
import unittest
from pathlib import Path
from execution import Store, execute


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'runs.sqlite3'
        self.store = Store(self.path)

    def tearDown(self):
        self.directory.cleanup()

    def test_success_persists_inputs_outputs_events_and_dependencies(self):
        run_id = self.store.create('solar energy')
        calls = []
        def invoke(stage, query, state):
            calls.append(stage)
            self.assertEqual(query, 'solar energy')
            return f'{stage} output'
        execute(self.store, run_id, invoke)
        result = Store(self.path).get(run_id)
        self.assertEqual(calls, ['search', 'reader', 'writer', 'critic'])
        self.assertEqual(result['run']['status'], 'completed')
        self.assertTrue(all(n['status'] == 'completed' for n in result['nodes']))
        self.assertEqual(result['nodes'][2]['input']['previous_outputs']['search'], 'search output')
        self.assertEqual(result['nodes'][2]['dependencies'], ['search', 'reader'])
        self.assertEqual(result['nodes'][3]['output'], 'critic output')
        self.assertEqual(result['events'][0]['type'], 'RUN_STARTED')
        self.assertEqual(result['events'][-1]['type'], 'RUN_COMPLETED')
        self.assertEqual(len(result['events']), 10)
        self.assertEqual(len(self.store.list_runs('solar')), 1)

    def test_failure_preserves_partial_outputs_and_redacts_errors(self):
        run_id = self.store.create('research')
        def invoke(stage, query, state):
            if stage == 'reader':
                raise RuntimeError('private-api-key')
            return 'actual source output'
        execute(self.store, run_id, invoke)
        record = self.store.get(run_id)
        self.assertEqual(record['run']['status'], 'failed')
        self.assertEqual([n['status'] for n in record['nodes']], ['completed', 'failed', 'skipped', 'skipped'])
        self.assertEqual(record['nodes'][0]['output'], 'actual source output')
        self.assertNotIn('private-api-key', str(record))
        self.assertEqual(record['events'][-1]['type'], 'RUN_FAILED')

    def test_invalid_queries(self):
        for value in (' ', 'x' * 2001):
            with self.assertRaises(ValueError):
                self.store.create(value)
        self.assertEqual(self.store.list_runs(), [])

if __name__ == '__main__':
    unittest.main()
