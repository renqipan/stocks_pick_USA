"""Verify static navigation, discovery metadata and the published research snapshot."""
import json
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://investai-three.vercel.app'
HOST = urlsplit(SITE).netloc
BLOCKED = re.compile(r'(?:^|[,\s])(?:noindex|none)(?:[,\s]|$)', re.I)


class Document(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.headings = 0
        self.canonical = []
        self.briefs = []
        self.in_head = self.in_title = False
        self.titles = []
        self.descriptions = []
        self.links = []
        self.outbound = set()
        self.ids = []
        self.schema = False
        self.structured = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        rel = (attrs.get('rel') or '').lower().split()
        if tag == 'head':
            self.in_head = True
        if tag == 'title' and self.in_head:
            self.in_title = True
            self.titles.append('')
        if tag == 'meta':
            name = (attrs.get('name') or '').strip().lower()
            content = attrs.get('content') or ''
            if self.in_head and name == 'description':
                self.descriptions.append(content)
            if name in ('robots', 'googlebot'):
                assert not BLOCKED.search(content), (self.path, name, content)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'h1':
            self.headings += 1
        if self.in_head and tag == 'link' and 'canonical' in rel:
            self.canonical.append(attrs['href'])
        if self.in_head and tag == 'link' and 'alternate' in rel and attrs.get('type') == 'text/markdown':
            self.briefs.append(urljoin(SITE+self.path, attrs['href']))
        if tag == 'script' and attrs.get('type') == 'application/ld+json':
            self.schema = True
        for key in ['href','src']:
            if attrs.get(key):
                url = urlsplit(urljoin(SITE+self.path, attrs[key]))
                self.links.append((self.path, url))
                if tag == 'a' and key == 'href' and 'nofollow' not in rel and url.netloc == HOST:
                    self.outbound.add(url.path or '/')

    def handle_data(self, data):
        if self.in_title:
            self.titles[-1] += data
        if self.schema:
            self.structured.append(json.loads(data))

    def handle_endtag(self, tag):
        if tag == 'head':
            self.in_head = False
        if tag == 'title':
            self.in_title = False
        if tag == 'script':
            self.schema = False


def check():
    robots = RobotFileParser()
    robots.parse((ROOT/'robots.txt').read_text().splitlines())
    sitemap = SITE + '/sitemap.xml'
    assert sitemap in (robots.site_maps() or []), 'Missing production Sitemap in robots.txt'
    assert robots.can_fetch('Googlebot', sitemap), 'Sitemap disallowed for Googlebot'
    ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    tree = ET.parse(ROOT/'sitemap.xml')
    assert tree.getroot().tag == ns+'urlset', 'Expected an XML sitemap'
    urls = tree.findall(ns+'url/'+ns+'loc')
    targets, outbound, links, alternates = {}, {}, [], {}
    metadata = {'title': {}, 'description': {}}
    for loc in urls:
        path = urlsplit(loc.text).path
        assert path.startswith('/') and loc.text == SITE+path and path not in targets, loc.text
        assert path == '/' or not path.endswith(('/', '.html')), ('Noncanonical URL', path)
        assert robots.can_fetch('Googlebot', loc.text), ('Googlebot blocked', path)
        page = ROOT/('index.html' if path=='/' else path[1:]+'.html')
        doc = Document(path)
        doc.feed(page.read_text())
        doc.close()
        assert doc.canonical == [loc.text] and doc.headings == 1, path
        assert len(doc.briefs) == 1, ('Missing or duplicate Markdown alternate', path)
        alternates[loc.text] = doc.briefs[0]
        for key, values in [('title', doc.titles), ('description', doc.descriptions)]:
            assert len(values) == 1 and values[0].strip(), ('Missing or repeated', key, path)
            normalized = ' '.join(values[0].casefold().split())
            previous = metadata[key].get(normalized)
            assert previous is None, ('Duplicate', key, previous, path)
            metadata[key][normalized] = path
        assert doc.structured[0]['url'] == loc.text
        assert len(doc.ids) == len(set(doc.ids)), (path,Counter(doc.ids).most_common(3))
        targets[path] = set(doc.ids)
        outbound[path] = doc.outbound
        links.extend(doc.links)
    assert '/' in targets, 'Homepage missing from sitemap'
    index = json.loads((ROOT/'data/v1/search.json').read_text())
    docs = index['documents']
    assert len(docs) == len(targets) == len({d['id'] for d in docs})
    assert {d['url']:d['markdown'] for d in docs} == alternates
    guide = (ROOT/'llms.txt').read_text()
    for d in docs:
        assert re.fullmatch(r'[a-z0-9-]+(?:/[a-z0-9-]+)*', d['id'])
        assert d['markdown'] == SITE+'/data/v1/briefs/'+d['id']+'.md'
        assert d['markdown'] in guide
        for bot in ('Googlebot','OAI-SearchBot','Claude-SearchBot','PerplexityBot'):
            assert all(robots.can_fetch(bot,d[key]) for key in ('url','markdown')), (bot,d['id'])
        md = (ROOT/urlsplit(d['markdown']).path[1:]).read_text()
        assert d['url'] in md and index['research_cutoff'] in md and index['quote_date'] in md
        for ref in re.findall(r'\]\(([^)]+)\)',md):
            assert ref.startswith('https://'), (d['id'],ref)
            links.append((d['markdown'],urlsplit(ref)))
    # Cover the site's catch-all Vercel header and any exact page overrides.
    for rule in json.loads((ROOT/'vercel.json').read_text()).get('headers', []):
        if rule['source'] in targets or rule['source'] in ('/(.*)', '/:path*', '/*'):
            for header in rule['headers']:
                if header['key'].lower() == 'x-robots-tag':
                    assert not BLOCKED.search(header['value']), (rule['source'], header)
    # Only follow real anchors. Catalog entries, canonical tags and feed links
    # cannot demonstrate that a page is reachable from the homepage.
    reached = {'/'}
    queue = ['/']
    while queue:
        for neighbor in outbound[queue.pop()]:
            if neighbor in targets and neighbor not in reached:
                reached.add(neighbor)
                queue.append(neighbor)
    assert reached == set(targets), ('Orphan pages', sorted(set(targets) - reached))
    for source, url in links:
        if url.hostname != HOST:
            continue
        path = url.path or '/'
        assert url.scheme == 'https' and url.netloc == HOST, (source, url)
        assert not path.endswith('.html'), ('Use clean internal URLs', source, path)
        assert path in targets or (ROOT/path.lstrip('/')).is_file(), (source,path)
        if url.fragment and path in targets:
            assert url.fragment in targets[path], (source,path,url.fragment)
    feed = ET.parse(ROOT/'feed.xml')
    for entry in feed.findall('channel/item'):
        assert urlsplit(entry.findtext('link')).path in targets
    payload = json.loads((ROOT/'market_feed.json').read_text())
    manifest = json.loads((ROOT/'data/v1/manifest.json').read_text())
    reviews = json.loads((ROOT/'data/v1/reviews.json').read_text())
    for field in ['as_of','quote_date','research_cutoff','latest_snapshot','revision']:
        assert reviews[field] == manifest[field] == index[field], field
    assert set(reviews['companies']) == {s['ticker'] for s in manifest['stocks']}
    assert set(reviews['topics']) == {'margin', 'cash', 'sales'}
    assert manifest['as_of'] == payload['as_of']
    assert json.loads((ROOT/urlsplit(manifest['latest_snapshot']).path[1:]).read_text()) == payload
    exposure = payload['supply_chain_view']['segment_exposure']
    assert set(exposure['Equipment']) >= {'AMAT', 'ASML', 'KLAC', 'LRCX'}
    assert all((ROOT/urlsplit(url).path[1:]).is_file() for url in manifest['endpoints'].values())
    for company in manifest['stocks']:
        stock = json.loads((ROOT/urlsplit(company['json']).path[1:]).read_text())
        task = reviews['companies'][company['ticker']]
        assert company['markdown'] == task['markdown'] == stock['markdown'] == alternates[company['url']]
        assert task['filings'] == stock['filings_url'] and task['json'] == company['json']
        assert task['checks'].keys() == reviews['topics'].keys()
        for topic, item in task['checks'].items():
            assert item['url'].split('#')[0] == company['url']
            assert urlsplit(item['url']).fragment in targets[urlsplit(company['url']).path]
            assert item['source'] == {'margin':stock['financials']['quarterly_source'],
                                      'cash':stock['financials']['cash_flow']['source'],
                                      'sales':stock['annual_estimate']['source']}[topic]
            assert item['claim'] and item['value'] and item['period']
        assert stock['quote'] == payload['quotes'][company['ticker']]
        assert stock['exposure'] == [layer for layer,tickers in exposure.items() if company['ticker'] in tickers]
        assert stock['quote']['date'] == manifest['quote_date']
        assert urlsplit(stock['url']).path in targets
        assert company['cik'].isdigit() and len(company['cik']) == 10
    print(f'Checked {len(targets)} canonical pages, {len(docs)} Markdown briefs, '
          f'{len(reviews["companies"])*len(reviews["topics"])} review tasks and {len(links)} link references.')


if __name__ == '__main__':
    check()
