"""Build source records only from observed search and extraction tool results."""
import hashlib
from urllib.parse import urlsplit


def collect_sources(record):
    sources = {}
    stage_by_node = {node['id']: node['stage'] for node in record['nodes']}
    def get(url):
        url = url.strip()
        try:
            parsed = urlsplit(url)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                return None
        except ValueError:
            return None
        if url not in sources:
            sources[url] = {'id': hashlib.sha256(url.encode()).hexdigest()[:12], 'url': url,
                            'website': parsed.hostname, 'title': '', 'snippet': '',
                            'query': '', 'extracted_content': '', 'extraction_status': 'not attempted',
                            'discovered_by': [], 'extracted_by': [], 'extracted_at': None}
        return sources[url]
    for event in record['events']:
        if event['type'] != 'TOOL_COMPLETED':
            continue
        payload = event['payload']; tool = payload.get('tool'); node = stage_by_node.get(event.get('node_id'))
        args = payload.get('input') or {}; output = payload.get('output') or ''
        if tool == 'web_search':
            for block in output.split('\n----\n'):
                fields = {}
                for line in block.splitlines():
                    name, sep, value = line.partition(': ')
                    if sep and name in ('Title', 'URL', 'Snippet'):
                        fields[name] = value.strip()
                source = get(fields.get('URL', ''))
                if source:
                    source['title'] = source['title'] or fields.get('Title', '')
                    source['snippet'] = source['snippet'] or fields.get('Snippet', '')
                    source['query'] = source['query'] or args.get('query', '')
                    if node and node not in source['discovered_by']:
                        source['discovered_by'].append(node)
        elif tool == 'scrape_url':
            source = get(args.get('url', ''))
            if source:
                failed = output.startswith(('Could not extract', 'No readable page', 'Only public', 'Local network'))
                source['extraction_status'] = 'failed' if failed else 'completed'
                source['extracted_content'] = '' if failed else output
                source['extraction_error'] = output if failed else ''
                source['extracted_at'] = event['timestamp']
                if node and node not in source['extracted_by']:
                    source['extracted_by'].append(node)
    return list(sources.values())
