import unittest
from citations import link_recorded_citations

class CitationTests(unittest.TestCase):
    def test_only_actual_sources_link_to_inspector(self):
        text='Known [source](https://example.org/a) and https://example.org/a. Unknown https://unknown.example/x.'
        result=link_recorded_citations(text,'run123',[{'url':'https://example.org/a','id':'src1'}])
        self.assertEqual(result.count('?run=run123&source=src1'),2)
        self.assertIn('https://unknown.example/x.',result)
        self.assertIn('](?run=run123&source=src1).',result)

if __name__=='__main__': unittest.main()
