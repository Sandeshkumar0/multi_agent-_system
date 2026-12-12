import unittest
from langchain_core.messages import AIMessage, ToolMessage
from runner import _agent_result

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

if __name__ == '__main__':
    unittest.main()
