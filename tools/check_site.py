"""Verify static navigation, discovery metadata and the published research snapshot."""
import json
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://investai-three.vercel.app'
links = []
targets = {}


class Document(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.headings = 0
        self.canonical = []
        self.ids = []
        self.schema = False
        self.structured = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'h1':
            self.headings += 1
        if tag == 'link' and attrs.get('rel') == 'canonical':
            self.canonical.append(attrs['href'])
        if tag == 'script' and attrs.get('type') == 'application/ld+json':
            self.schema = True
        for key in ['href','src']:
            if key in attrs:
                links.append((self.path,urlsplit(urljoin(SITE+self.path,attrs[key]))))

    def handle_data(self, data):
        if self.schema:
            self.structured.append(json.loads(data))

    def handle_endtag(self, tag):
        if tag == 'script':
            self.schema = False


def check():
    urls = ET.parse(ROOT/'sitemap.xml').findall('.//{*}loc')
    for loc in urls:
        path = urlsplit(loc.text).path
        assert loc.text == SITE+path and path not in targets
        page = ROOT/('index.html' if path=='/' else path[1:]+'.html')
        doc = Document(path)
        doc.feed(page.read_text())
        assert doc.canonical == [loc.text] and doc.headings == 1, path
        assert doc.structured[0]['url'] == loc.text
        assert len(doc.ids) == len(set(doc.ids)), (path,Counter(doc.ids).most_common(3))
        targets[path] = set(doc.ids)
    for source, url in links:
        if url.hostname != urlsplit(SITE).hostname:
            continue
        path = url.path
        assert path in targets or (ROOT/path.lstrip('/')).is_file(), (source,path)
        if url.fragment and path in targets:
            assert url.fragment in targets[path], (source,path,url.fragment)
    feed = ET.parse(ROOT/'feed.xml')
    for entry in feed.findall('channel/item'):
        assert urlsplit(entry.findtext('link')).path in targets
    payload = json.loads((ROOT/'market_feed.json').read_text())
    manifest = json.loads((ROOT/'data/v1/manifest.json').read_text())
    assert manifest['as_of'] == payload['as_of']
    assert json.loads((ROOT/urlsplit(manifest['latest_snapshot']).path[1:]).read_text()) == payload
    exposure = payload['supply_chain_view']['segment_exposure']
    assert set(exposure['Equipment']) >= {'AMAT', 'ASML', 'KLAC', 'LRCX'}
    assert all((ROOT/urlsplit(url).path[1:]).is_file() for url in manifest['endpoints'].values())
    for company in manifest['stocks']:
        stock = json.loads((ROOT/urlsplit(company['json']).path[1:]).read_text())
        assert stock['quote'] == payload['quotes'][company['ticker']]
        assert stock['exposure'] == [layer for layer,tickers in exposure.items() if company['ticker'] in tickers]
        assert stock['quote']['date'] == manifest['quote_date']
        assert urlsplit(stock['url']).path in targets
        assert company['cik'].isdigit() and len(company['cik']) == 10
    print(f'Checked {len(targets)} canonical pages and {len(links)} link references.')


if __name__ == '__main__':
    check()
