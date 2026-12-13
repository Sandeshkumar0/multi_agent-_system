"""Link report URLs to sources that were actually observed in this run."""
import re
from urllib.parse import urlencode

_LINK_OR_URL = re.compile(r'\[([^\]]+)\]\((https?://[^\s)]+)\)|(https?://[^\s<>)]+)')


def link_recorded_citations(report, run_id, sources):
    by_url = {item['url']: item['id'] for item in sources}
    def replace(match):
        label, linked_url, plain_url = match.groups()
        url = linked_url or plain_url
        suffix = ''
        if plain_url:
            while url and url[-1] in '.,;:':
                suffix = url[-1] + suffix
                url = url[:-1]
        source_id = by_url.get(url)
        if not source_id:
            return match.group(0)
        target = '?' + urlencode({'run': run_id, 'source': source_id})
        return '[' + (label or url) + '](' + target + ')' + suffix
    return _LINK_OR_URL.sub(replace, report)
