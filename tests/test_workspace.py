import os
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest
from execution import Store, execute
from sources import collect_sources

class WorkspaceTest(unittest.TestCase):
    def test_reopens_run_and_shows_actual_source_and_report(self):
        with tempfile.TemporaryDirectory() as directory:
            old = os.environ.get('RESEARCH_DB_PATH')
            os.environ['RESEARCH_DB_PATH'] = str(Path(directory) / 'history.sqlite3')
            try:
                store = Store()
                run = store.create('Observable test source')
                def invoke(stage, topic, state):
                    if stage == 'search':
                        return ('Search summary', [{'tool': 'web_search', 'input': {'query': topic}, 'output': 'URL: https://example.org'}])
                    if stage == 'writer':
                        return 'Report: [Example](https://example.org)'
                    return stage + ' output'
                execute(store, run, invoke)
                app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=30).run()
                next(button for button in app.button if 'Observable test source' in button.label).click().run()
                self.assertFalse(app.exception)
                self.assertTrue(any(item.value == 'Research report' for item in app.subheader))
                self.assertTrue(any('https://example.org' in str(item.value) for item in app.text))
                self.assertEqual(len(app.tabs), 6)
                source = collect_sources(store.get(run))[0]
                self.assertTrue(any('?run=' + run + '&source=' + source['id'] in item.value for item in app.markdown))
                app.query_params['run'] = run
                app.query_params['source'] = source['id']
                app.run()
                self.assertFalse(app.exception)
                self.assertTrue(any('Source selected from the report citation' in item.value for item in app.info))
            finally:
                if old is None:
                    os.environ.pop('RESEARCH_DB_PATH', None)
                else:
                    os.environ['RESEARCH_DB_PATH'] = old

if __name__ == '__main__':
    unittest.main()
