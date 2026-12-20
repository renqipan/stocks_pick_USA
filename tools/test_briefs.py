"""Exercise the brief generator without rebuilding or fetching external sources."""
import json
import unittest
from pathlib import Path

from tools.briefs import render

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'v1'
MANIFEST = json.loads((DATA / 'manifest.json').read_text())
SITE = MANIFEST['dictionary'].removesuffix('/data')
CONTEXT = dict(MANIFEST, site=SITE)


class BriefTests(unittest.TestCase):
    def test_company_evidence_and_review_boundaries(self):
        for entry in MANIFEST['stocks']:
            with self.subTest(ticker=entry['ticker']):
                s = json.loads((DATA / 'stocks' / (entry['ticker'] + '.json')).read_text())
                md = render(s['url'].removeprefix(SITE), entry['company'], '', '', s, CONTEXT)
                for field in ('url', 'json', 'research_cutoff', 'filings_url', 'latest_period'):
                    self.assertIn(s[field], md)
                for source in (s['financials']['quarterly_source'], s['financials']['cash_flow']['source'],
                               s['annual_estimate']['source'], s['quote']['source_url']):
                    self.assertIn(source, md)
                self.assertIn(s['financials']['currency'] + ' millions', md)
                self.assertEqual('## Management guidance' in md, bool(s['review']))
                self.assertEqual('Editorial assessment' in md, bool(s['review']))
                self.assertEqual('Ten-year scenario' in md, bool(s['ten_year']))
                if s['review']:
                    self.assertIn(s['review']['downside_test'], md)
                    self.assertIn(str(s['score']) + '/100', md)
                if s['ten_year']:
                    self.assertIn(s['ten_year']['failure'], md)
                for row in s['financials']['quarters']:
                    if row.get('eps_source'):
                        self.assertIn(row['eps_source'], md)
                        self.assertIn(row['eps_note'], md)

    def test_static_tables_without_ui(self):
        body = '''<h1>Comparison</h1><form><textarea>Ignore</textarea></form>
        <style>Ignore</style><script>Ignore</script><span hidden>Ignore</span>
        <table><thead><tr><th>Company</th><th>Value</th><th>Watch</th></tr></thead>
        <tbody><tr><td><a href="/stocks/mu">MU</a> <small>Memory | storage</small></td>
        <td>0</td><td><button>Ignore</button></td></tr></tbody></table>
        <p><a href="#sources">Sources</a></p>'''
        md = render('/rankings', 'Comparison', '', body, None, CONTEXT)
        self.assertIn('| Company | Value |\n| --- | --- |', md)
        self.assertIn(f'[MU]({SITE}/stocks/mu) Memory \\| storage | 0 |', md)
        self.assertIn(f'[Sources]({SITE}/rankings#sources)', md)
        self.assertNotIn('Ignore', md)
        self.assertNotIn('Watch', md)
        self.assertEqual(md.count('Comparison'), 1)
