import unittest
from unittest.mock import patch
from tools import _public_url, scrape_url

class UrlSafetyTests(unittest.TestCase):
    def test_rejects_internal_and_credential_urls(self):
        for url in ('http://127.0.0.1/', 'http://169.254.169.254/', 'http://localhost/', 'http://db.internal/', 'file:///etc/passwd', 'https://user:password@example.com/'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                _public_url(url)

    def test_extraction_uses_remote_service(self):
        class Fake:
            def extract(self, urls):
                self.urls = urls
                return {'results': [{'raw_content': 'source content'}]}
        client = Fake()
        with patch('tools._tavily_client', return_value=client):
            self.assertEqual(scrape_url.invoke({'url': 'https://example.com/story'}), 'source content')
        self.assertEqual(client.urls, ['https://example.com/story'])

if __name__ == '__main__':
    unittest.main()
