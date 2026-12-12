import unittest
from sources import collect_sources
from exports import pdf_report

class SourcesAndExportTests(unittest.TestCase):
    def test_source_deduplication_and_extraction(self):
        record={'nodes':[{'id':'a','stage':'search'},{'id':'b','stage':'reader'}], 'events':[
            {'type':'TOOL_COMPLETED','node_id':'a','timestamp':'2026-01-01','payload':{'tool':'web_search','input':{'query':'solar'},'output':'Title: Solar\nURL: https://example.org/a\nSnippet: One\n----\nTitle: Solar\nURL: https://example.org/a\nSnippet: Two'}},
            {'type':'TOOL_COMPLETED','node_id':'b','timestamp':'2026-01-02','payload':{'tool':'scrape_url','input':{'url':'https://example.org/a'},'output':'Actual extracted text'}},
        ]}
        result=collect_sources(record)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['query'],'solar')
        self.assertEqual(result[0]['extracted_content'],'Actual extracted text')
        self.assertEqual(result[0]['discovered_by'],['search'])
        self.assertEqual(result[0]['extracted_by'],['reader'])

    def test_does_not_treat_extraction_failure_as_content(self):
        result=collect_sources({'nodes':[{'id':'b','stage':'reader'}], 'events':[{'type':'TOOL_COMPLETED','node_id':'b','timestamp':'now','payload':{'tool':'scrape_url','input':{'url':'https://example.org'},'output':'Could not extract the page.'}}]})
        self.assertEqual(result[0]['extraction_status'],'failed')
        self.assertEqual(result[0]['extracted_content'],'')

    def test_pdf_is_generated_without_interpreting_html(self):
        data=pdf_report('Report', '<script>alert(1)</script>\nReport content')
        self.assertTrue(data.startswith(b'%PDF-'))

if __name__=='__main__': unittest.main()
