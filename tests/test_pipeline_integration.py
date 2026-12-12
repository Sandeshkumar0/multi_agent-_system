import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from execution import Store, execute
from runner import invoke
from sources import collect_sources

class ToolModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

class AgentPipelineIntegrationTests(unittest.TestCase):
    def test_real_agent_wiring_with_stubbed_providers(self):
        search = ToolModel(responses=[AIMessage(content='', tool_calls=[{'name':'web_search','args':{'query':'solar'},'id':'search1','type':'tool_call'}]), AIMessage(content='Solar source: https://example.org/a')])
        reader = ToolModel(responses=[AIMessage(content='', tool_calls=[{'name':'scrape_url','args':{'url':'https://example.org/a'},'id':'reader1','type':'tool_call'}]), AIMessage(content='Extracted source text')])
        writer = ToolModel(responses=[AIMessage(content='Report with https://example.org/a')])
        critic = ToolModel(responses=[AIMessage(content='Score: 8/10')])
        class Tavily:
            def search(self, **kwargs):
                return {'results':[{'title':'Solar', 'url':'https://example.org/a', 'content':'Solar snippet'}]}
            def extract(self, **kwargs):
                return {'results':[{'raw_content':'Observed page text'}]}
        with tempfile.TemporaryDirectory() as directory:
            store=Store(Path(directory)/'run.sqlite3')
            run_id=store.create('solar')
            with patch('agents._llm', side_effect=[search,reader,writer,critic]), patch('tools._tavily_client',return_value=Tavily()):
                execute(store,run_id,invoke)
            record=store.get(run_id)
            self.assertEqual(record['run']['status'],'completed',record)
            self.assertEqual(record['nodes'][2]['output'],'Report with https://example.org/a')
            kinds=[event['type'] for event in record['events']]
            self.assertLess(kinds.index('TOOL_STARTED'), kinds.index('TOOL_COMPLETED'))
            self.assertLess(kinds.index('TOOL_COMPLETED'), kinds.index('AGENT_COMPLETED'))
            sources=collect_sources(record)
            self.assertEqual(sources[0]['extracted_content'],'Observed page text')
            self.assertEqual(sources[0]['discovered_by'],['search'])
            self.assertEqual(sources[0]['extracted_by'],['reader'])

if __name__=='__main__': unittest.main()
