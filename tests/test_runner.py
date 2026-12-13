import unittest
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from runner import _agent_result, UsageCollector

class ToolCaptureTests(unittest.TestCase):
    def test_captures_real_tool_inputs_and_outputs_without_reasoning(self):
        result = {'messages': [
            AIMessage(content='private intermediate text', tool_calls=[{'name': 'web_search', 'args': {'query': 'solar'}, 'id': 'call-1', 'type': 'tool_call'}]),
            ToolMessage(content='Title: Example\nURL: https://example.org', tool_call_id='call-1'),
            AIMessage(content='Search summary'),
        ]}
        output, tools = _agent_result(result)
        self.assertEqual(output, 'Search summary')
        self.assertEqual(tools[0]['input']['query'], 'solar')
        self.assertIn('https://example.org', tools[0]['output'])
        self.assertNotIn('private intermediate text', str(tools))

    def test_usage_collector_only_records_reported_counts(self):
        collector = UsageCollector()
        message = AIMessage(content='test', usage_metadata={'input_tokens': 5, 'output_tokens': 7, 'total_tokens': 12})
        collector.on_llm_end(LLMResult(generations=[[ChatGeneration(message=message)]]))
        self.assertEqual(collector.records[0]['usage']['total_tokens'], 12)
        collector.on_llm_end(LLMResult(generations=[[ChatGeneration(message=AIMessage(content='none'))]]))
        self.assertEqual(len(collector.records), 1)

if __name__ == '__main__':
    unittest.main()
