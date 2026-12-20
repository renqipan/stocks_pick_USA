"""Build the public static report, per-issuer evidence files and discovery feeds."""
import json
import re
from datetime import date, datetime
from email.utils import format_datetime
from html import escape as esc, unescape
from pathlib import Path
from statistics import median

import agents
import briefs
import history


ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://investai-three.vercel.app'
V = 'data/v1/'
TOOLS = ROOT / 'tools'
EVENT = V + 'events/MU/FY27Q1/r1.json'
ARTICLE = '/research/mu/fy2027-q1'
REPORTS = {
    'today': ('/stock-screen', 'Semiconductor Stock Screener & Conviction Scores',
              'Review valuations, earnings, cash conversion and entry criteria for 12 U.S.-listed semiconductor stocks. Inspect the six factors behind each score.'),
    'prices': ('/markets', 'Semiconductor Stock Prices & Market Indexes',
               'Compare closing prices and daily changes for chip companies, SOXX and SPY alongside the PHLX Semiconductor Index, Nasdaq Composite and S&P 500.'),
    'capital': ('/capital-flow', 'AI Infrastructure Spending & Semiconductor Demand',
                'Trace capital spending from cloud providers to data centers, chip designers, equipment makers and memory suppliers. Compare plans with reported cash flow.'),
    'news': ('/news', 'Semiconductor News & Research',
             'Read dated semiconductor industry updates with sources, company filings and the investment implications of chip demand, export policy and capacity changes.'),
    'chain': ('/supply-chain', 'Semiconductor Supply Chain & Equipment Companies',
              'Explore the U.S.-listed companies supplying fabrication equipment, memory, packaging, testing, optical links and power for AI infrastructure.'),
    'longterm': ('/long-term-research', 'Long-Term Semiconductor Stocks & 10x Scenario Model',
                 'Test the revenue growth, margin, share dilution and valuation required for a tenfold return over ten years. Compare ten semiconductor technology companies.')
}
legacy_routes = {}


def write(path, content):
    f = ROOT / path
    f.parent.mkdir(exist_ok=True, parents=True)
    f.write_text(content.strip() + '\n', encoding='utf-8')


def save(path, obj):
    write(path, json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False))


def load(path):
    return json.loads((ROOT / path).read_text())


def freeze(path, obj):
    if (ROOT / path).exists() and load(path) != obj:
        raise ValueError(f'Published snapshot {path} changed. Create a new revision.')
    save(path, obj)


B = load('market_feed.json')
D = B['strict_scoring']
REV = D['reviews']
Q = B['quotes']
DATE = B['as_of']
CUT = B['research_cutoff']
SCORE_CUT = D['review_cutoff']
REVISION = B.get('revision', {})
RELEASE = REVISION.get('issued_at', CUT)
WEEK = load('research/events/week-2026-12-18.json')
WEEK_PATH = WEEK['url'].removeprefix(BASE)
WEEK_FILE = B['weekly_review']['json'].removeprefix(BASE+'/')
WEEK_TITLE = 'Chip stocks rally, but only 10 of 29 beat SOXX'
WEEK_DESC = 'All 29 stocks rose from December 11 to 18. Compare each return with SOXX, check volume and review the latest news on TSMC, Micron and NVIDIA.'
LAYERS = B['supply_chain_view']['segment_exposure']
CLOSE = B['quote_source']['as_of']
OLD_DATE = D['score_changes_since_prior_review']['prior_date']
OLD = load(V + 'snapshots/' + OLD_DATE + '.json')
TEN = {i['ticker']: i for i in B['ten_x_screen']['candidates'] + B['ten_x_screen']['comparison_universe']}
FIN = load('research/financials.json')
ISSUERS = load('research/companies.json')
PRICES = load('research/prices.json')
EVENT_MU = load('research/events/MU-FY27Q1.json')
LABELS = dict(zip(D['weights'], ['Fundamentals', 'Expectations', 'Moat', 'Valuation', 'Quality', 'Evidence']))
GROUPS = {
    'equipment': ('Fab equipment', 'AMAT ASML LRCX KLAC ACMR',
                  'Track tool orders through shipment and customer acceptance. New fabs can raise orders years before suppliers collect cash. Compare service revenue, China exposure and the mix of logic and memory customers.'),
    'foundry': ('Foundry & manufacturing', 'TSM GFS INTC',
                'Compare capacity utilization, wafer mix and investment per dollar of revenue. Intel also sells processors. Its consolidated margin includes businesses outside foundry services.'),
    'memory': ('Memory & storage', 'MU SNDK',
               'Separate pricing from bit shipments. Higher selling prices can conceal weaker unit demand. Micron includes DRAM and high-bandwidth memory, while Sandisk offers a closer look at NAND.'),
    'compute': ('Compute & custom silicon', 'NVDA AMD AVGO MRVL',
                'Compare accelerator sales with the cash collected from customers. Check whether commitments to finance server purchases or issue warrants change per-share returns.'),
    'connectivity': ('Connectivity & optics', 'CRDO ALAB COHR LITE POET',
                     'Compare copper and optical links by distance and power per bit. A design win only contributes to reported revenue once orders ship. Look for dependence on one buyer.'),
    'test': ('Packaging, test & yield', 'ONTO FORM CAMT AEHR PDFS',
             'More complex packages can require additional inspection and test steps. Compare backlog conversion, collection times and the cost of adding production capacity.'),
    'analog': ('Analog, embedded & power', 'ADI TXN NXPI QCOM VICR',
               'Compare inventory and cash conversion as customers replenish industrial, automotive and handset parts. Check licensing income separately from chip shipments.')
}
SECTOR = {t: slug for slug, (_, names, _) in GROUPS.items() for t in names.split()}
assert set(ISSUERS) == set(SECTOR) == set(FIN)
LONG_DATE = date.fromisoformat(DATE).strftime('%B %d, %Y')
SHORT_CLOSE = date.fromisoformat(CLOSE).strftime('%B %d')
pages = {}
documents = []
stocks = {}
catalog = []
changes = []
header = (TOOLS / 'header.html').read_text()
footer = (TOOLS / 'footer.html').read_text().replace('@@DATE@@', LONG_DATE).replace('@@CLOSE@@', SHORT_CLOSE)


def snapshot(doc):
    version = doc.get('revision', {}).get('number', 1)
    suffix = f'-r{version}' if version > 1 else ''
    return 'snapshots/' + doc['as_of'] + suffix + '.json'


CONTEXT = dict(site=BASE, as_of=DATE, research_cutoff=CUT, quote_date=CLOSE,
               revision=REVISION.get('number', 1), latest_snapshot=BASE+'/'+V+snapshot(B))


def document_id(path):
    return path.strip('/') or 'overview'


def markdown(path):
    return '/'+V+'briefs/'+document_id(path)+'.md'


def name(t):
    return ISSUERS[t]['company']


def link(url, label):
    return f'<a href="{esc(url)}">{esc(str(label))}</a>'


def stocklink(t):
    return link('/stocks/' + t.lower(), t)


def pct(v):
    return f'{v:+.1f}%' if v is not None else '—'


def multiple(v):
    return f'{v:.2f}×' if v is not None else '—'


def money(v, unit='$'):
    if v is None:
        return '—'
    scale, suffix = (1e6, 'T') if abs(v) >= 1e6 else ((1000, 'B') if abs(v) >= 1000 else (1, 'M'))
    return f'{unit}{v / scale:,.2f}{suffix}'


def change(v):
    positive = v >= 0
    return f'<span class="change {"gain" if positive else "loss"}">{icon("ArrowUpRight" if positive else "ArrowDownRight")}{v:+.2f}%</span>'


def icon(key):
    return f'<svg class="icon" aria-hidden="true"><use href="#i-{key}"></use></svg>'


def table(headers, rows, caption='', attrs=''):
    head = ''.join(f'<th scope="col">{esc(k)}</th>' for k in headers)
    body = []
    for row in rows:
        attributes, cells = row if isinstance(row, tuple) else ('', row)
        assert len(cells) == len(headers)
        body.append(f'<tr{attributes}>' + ''.join(f'<td data-label="{esc(k)}">{v}</td>' for k, v in zip(headers, cells)) + '</tr>')
    return f'<div class="grid-table panel" {attrs}><table aria-label="{esc(caption)}"><thead><tr>{head}</tr></thead><tbody>' + '\n'.join(body) + '</tbody></table></div>'


def record(t):
    f, q = FIN[t], Q[t]
    r, ten = REV.get(t), TEN.get(t)
    prev = OLD['quotes'].get(t, {})
    score = r['score'] if r else None
    slug = SECTOR[t]
    c = f['cash_flow']
    c['cash_after_capex_m'] = round(c['operations_m'] - c['capex_m'], 4)
    for period in f['quarters']:
        period['operating_margin_pct'] = round(period['operating_income_m'] / period['revenue_m'] * 100, 3) if period['revenue_m'] else None
    url = BASE + '/stocks/' + t.lower()
    j = BASE + '/' + V + 'stocks/' + t + '.json'
    tags = [layer for layer, tickers in LAYERS.items() if t in tickers]
    assert tags, 'Missing supply-chain classification for ' + t
    meta = dict(ticker=t, **ISSUERS[t], sector=slug, exposure=tags, score=score, url=url, json=j,
                markdown=BASE+markdown('/stocks/'+t.lower()),
                latest_period=f['quarters'][0]['period'], coverage='scored' if r else ('ten_year' if ten else 'comparison'))
    price = PRICES[t]
    assert price['close'][-1] == q['last'] and price['dates'][-1] == q['date'] == CLOSE
    assert len(f['quarters']) == 4 and len(set(a['period'] for a in f['quarters'])) == 4
    assert c['currency'] == f['currency']
    gaps = [] if r else ['conviction_score', 'reviewed_guidance']
    if not f['historical_pe']:
        gaps.append('historical_pe')
    if not q['forward_pe']:
        gaps.append('forward_pe')
    meta['missing'] = gaps
    annual = dict(kind='analyst_estimate', fiscal_year=q['fiscal_year'], currency={'$':'USD', 'NT$':'TWD', '€':'EUR'}[q['estimate_currency']],
                  sales_m=q['analyst_annual_sales_m'], observed_at=SCORE_CUT, source=q['forecast_url'], note=q['notes'])
    if prev.get('analyst_annual_sales_m') and prev['fiscal_year'] == q['fiscal_year'] and prev['estimate_currency'] == q['estimate_currency']:
        old_sales = prev['analyst_annual_sales_m']
        annual.update(previous_sales_m=old_sales, previous_observation=OLD['research_cutoff'],
                      change_m=round(annual['sales_m']-old_sales, 4))
    stock = dict(schema_version='1.0', **meta, as_of=DATE, research_cutoff=CUT, quote_currency='USD', quote=q,
                 price_history=price, financials=f, annual_estimate=annual, review=r,
                 ten_year=ten, filings_url='https://www.sec.gov/edgar/browse/?CIK=' + ISSUERS[t]['cik'],
                 filing_monitor=BASE+'/api/filings?ticker='+t, score_history=[], events=[],
                 news=[e for e in B['source_intelligence'] if t in e.get('tickers', [])])
    stock['weekly_review'] = dict(url=WEEK['url'], price_date=WEEK['price_date'], week_start=WEEK['week_start'],
                                  **WEEK['market'][t])
    stock['latest_filing'] = WEEK['latest_filings'][t]
    if t == 'MU':
        stock['events'].append(dict(url=BASE+ARTICLE, json=BASE+'/'+EVENT, **EVENT_MU['event'],
                                    release=EVENT_MU['sources']['release'], filing=EVENT_MU['sources']['quarterly_filing']))
    if r:
        for doc in [OLD, B]:
            d = doc['strict_scoring']
            review = d['reviews'][t]
            audit = d['focused_score_audit'][t]
            before = d['previous_review']['scores'][t]
            delta = {k:audit[k]-before[k] for k in LABELS if audit[k] != before[k]}
            assert delta == review['factor_changes'] and sum(delta.values()) == review['change']
            assert sum(audit[k] for k in LABELS) == review['score'] == audit['total']
            assert all(0 <= audit[k] <= d['weights'][k] for k in LABELS)
            if not stock['score_history']:
                stock['score_history'].append(dict(as_of=d['previous_review']['cutoff'][:10], factors=before))
            stock['score_history'].append(dict(as_of=doc['as_of'], factors=audit))
            if delta:
                changes.append(dict(ticker=t, observed_at=d['review_cutoff'] if doc.get('score_snapshot') else doc['research_cutoff'], type='editorial_review',
                                    previous_score=review['previous_score'], score=review['score'], factor_changes=delta,
                                    reason=review['score_rationale'], source_ids=list(review['sources']), sources=review['sources'],
                                    snapshot=doc.get('score_snapshot', BASE+'/'+V+snapshot(doc)), url=url))
        stock.update(methodology_version=D['methodology_version'], score_weights=D['weights'], score_cutoff=SCORE_CUT)
        assert r['guidance_check']['analyst_annual_sales_m'] == annual['sales_m']
    if annual.get('change_m'):
        changes.append(dict(ticker=t, type='estimate_revision', metric='annual_sales', **annual, url=url))
    stocks[t] = stock
    save(V+'stocks/'+t+'.json', stock)
    return meta


def publish_data():
    freeze(V+snapshot(B), B)
    freeze(WEEK_FILE, WEEK)
    coverage = load(V+'snapshots/2026-12-20-r2.json')
    changes.append(dict(type='coverage_revision', ticker=None, observed_at=coverage['revision']['issued_at'],
                        metric='segment_exposure', snapshot=BASE+'/'+V+snapshot(coverage), **coverage['revision']))
    changes.append(dict(type='weekly_review', ticker=None, observed_at=RELEASE, record=BASE+'/'+WEEK_FILE,
                        url=WEEK['url'], snapshot=BASE+'/'+V+snapshot(B), **REVISION))
    freeze(EVENT, EVENT_MU)
    entries = [record(t) for t in ISSUERS]
    for key, label in [('release','earnings_release'), ('quarterly_filing','periodic_filing')]:
        s = EVENT_MU['sources'][key]
        changes.append(dict(ticker='MU', type=label, observed_at=s['accepted_at'], period='FY2027-Q1',
                            source_ids=[key], source=s['document_url'], metrics=[a['id'] for a in EVENT_MU['facts'] if a['source_id']==key],
                            record=BASE+'/'+EVENT, url=BASE+ARTICLE))
    changes.sort(key=lambda row:datetime.fromisoformat(row['observed_at']), reverse=True)
    save(V+'changes.json', dict(schema_version='1.0', as_of=DATE, changes=changes))
    save(V+'rankings.json', dict(schema_version='1.0', as_of=DATE, score_cutoff=SCORE_CUT, methodology_version=D['methodology_version'],
         weights=D['weights'], threshold=D['fresh_buy_threshold'], hard_gates=D['hard_gates'],
         rankings=[dict(ticker=t, score=r['score'], change=r['change'], factors=D['focused_score_audit'][t],
                        fresh_entry=r['fresh_entry'], url=stocks[t]['url']) for t,r in REV.items()]))
    paths = dict(rankings='rankings.json', history='history.json', changes='changes.json', schema='stock.schema.json',
                 micron_event='events/MU/FY27Q1/r1.json', search='search.json', reviews='reviews.json',
                 weekly_review=WEEK_FILE.removeprefix(V))
    save(V+'manifest.json',dict(schema_version='1.0', as_of=DATE, research_cutoff=CUT, quote_date=CLOSE,
         revision=REVISION.get('number', 1), published_at=RELEASE, score_cutoff=SCORE_CUT, latest_snapshot=BASE+'/'+V+snapshot(B),
         formats=['text/html','text/markdown','application/json','application/rss+xml'], stocks=entries,
         dictionary=BASE+'/data', agent_guide=BASE+'/agents',
         mcp=BASE+'/api/mcp', feed=BASE+'/feed.xml', endpoints={k:BASE+'/'+V+v for k,v in paths.items()},
         snapshots=[BASE+'/'+V+'snapshots/'+p.name for p in sorted((ROOT/V/'snapshots').glob('*.json'), key=lambda p:(p.name[:10],len(p.name),p.name))],
         limitations='US listings and ADRs. Peer coverage is selective. Estimate observations are intermittent. No real-time prices.'))


def page(path, title, desc, body, label='Research', schema=None, terms='', dataset=None):
    pages[path] = title
    url = BASE + path
    brief = markdown(path)
    company = stocks[path.split('/')[-1].upper()] if label == 'Company' else None
    content = briefs.render(path, title, desc, body, company, CONTEXT)
    write(brief[1:], content)
    # Include distinctive terms from the evidence, without indexing the URL paths or footer.
    body_text = re.sub(r'https?://[^\s)]+', '', content.partition('## Review notes')[0])
    vocabulary = sorted(set(re.findall(r'\b[a-z][a-z0-9-]{2,}\b', body_text.lower())))
    documents.append(dict(id=document_id(path), title=title, url=url, summary=desc,
                          keywords=(label+' '+terms).strip(), vocabulary=' '.join(vocabulary),
                          markdown=BASE+brief))
    browser_title = title + (' Stock Research' if label == 'Company' else '')
    h = re.sub(r'<title>.*?</title>', f'<title>{esc(browser_title)} · SiliconScope</title>', header)
    h = re.sub(r'<meta name="description".*?>', f'<meta name="description" content="{esc(desc)}">', h)
    extra = f'''  <link rel="canonical" href="{url}">
  <link rel="alternate" type="text/markdown" title="Markdown brief" href="{brief}">
  <link rel="alternate" type="application/rss+xml" title="SiliconScope research" href="/feed.xml">
  <link rel="alternate" type="application/json" title="Research data" href="/{dataset or (V+'manifest.json')}">
  <meta property="og:title" content="{esc(browser_title)} · SiliconScope">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:url" content="{url}">'''
    data = {'@context':'https://schema.org','@type':'WebPage','url':url,'name':title,'description':desc,'dateModified':RELEASE}
    if schema:
        data.update(schema)
    extra += '\n  <script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace('</','<\\/') + '</script>'
    h = h.replace('</head>', extra+'\n</head>')
    if path == '/':
        # Public Search Console verification for the production URL-prefix property.
        verification = '<meta name="google-site-verification" content="mEpdAtM1Af6DNoCR33KKxrjpJ63O0W55m-b4jpxAmAo" />'
        h = h.replace('</head>', '  '+verification+'\n</head>')
    foot = footer.replace('@@MARKDOWN@@', brief)
    active = '/' + path.split('/')[1]
    h = h.replace(f'<a href="{active}"', f'<a aria-current="page" href="{active}"')
    if path != '/':
        foot = foot.replace('href="#top"', 'href="/"').split('  <dialog id="index-dialog"')[0] + '</body>\n</html>'
        catalog.append(dict(title=title,group=label,hash=path,terms=' '.join((title,label,desc,terms)).lower()))
    main = '<main id="content" tabindex="-1"' + (' class="shell library-page"' if path != '/' and label != 'Section' else '') + '>'
    write(path.lstrip('/')+'.html' if path != '/' else 'index.html', h+main+'\n'+body+'\n</main>\n'+foot)


def intro(kicker, heading, summary, actions=''):
    return f'''<header class="lib-head">
    <div class="edition"><span><i></i>{kicker}</span><time datetime="{DATE}">{LONG_DATE}</time></div>
    <div class="lib-row"><h1>{heading}</h1>{actions}</div>
    <p>{summary}</p></header>'''


def metrics(items):
    return '<div class="metrics panel">'+''.join(f'<div><span>{k}</span><strong>{v}</strong><small>{desc}</small></div>' for k,v,desc in items)+'</div>'


def titlebar(title, action='', anchor=''):
    attr = f' id="{anchor}"' if anchor else ''
    return f'<div class="lib-row subheading"{attr}><h2>{title}</h2>{action}</div>'


def notes(items):
    return '<div class="note-grid">'+''.join(f'<article class="panel note"><h3>{k}</h3><p>{v}</p></article>' for k,v in items)+'</div>'


def sourcebar(items):
    return '<p class="references">' + ' '.join(link(url,title) for title,url in items.items() if url) + '</p>'


def savebutton(t):
    return f'<button type="button" class="outline save" data-save="{t}" aria-pressed="false" aria-label="Save {t}" hidden>+ Save</button>'


def sectorlink(slug):
    return link('/sectors/'+slug, GROUPS[slug][0])


def currency(t):
    return {'USD':'$', 'TWD':'NT$', 'EUR':'€'}[FIN[t]['currency']]


def trends(t):
    f, c = FIN[t], FIN[t]['cash_flow']
    unit = currency(t)
    def number(v):
        return f'{v:,.2f}'.rstrip('0').rstrip('.') if v is not None else '—'
    peak = max(a['revenue_m'] for a in f['quarters'])
    rows = []
    for a in f['quarters']:
        value = a['revenue_m']
        bar = f'<span class="period-bar"><i style="width:{value/peak*100:.2f}%"></i><b>{number(value)}</b></span>'
        rows.append([a['period'], bar, pct(a['growth_pct']), number(a['operating_income_m']), pct(a['operating_margin_pct']), number(a['net_income_m']), number(a['eps'])])
    html = titlebar('Quarterly results',link(f['quarterly_source'],'Reported financials ↗'),'financials')
    html += f'<p>Fiscal quarters · {f["currency"]} millions except EPS and percentages. Growth compares the same quarter a year earlier.</p>'
    html += table(['Quarter','Revenue','Growth','Operating profit','Op. margin','Net income','EPS'], rows, 'Reported quarterly results')
    for a in (q for q in f['quarters'] if q.get('eps_source')):
        html += '<p>'+link(a['eps_source'],a['period']+' EPS · issuer filing ↗')+' '+esc(a['eps_note'])+'</p>'
    if t=='TSM':
        html += '<p>TSMC reports in TWD per ordinary share. The U.S. quote is per ADR. The U.S. dollar growth rate in the review differs because of currency translation.</p>'
    op, spend, after, ni = (c[key] for key in ('operations_m','capex_m','cash_after_capex_m','net_income_m'))
    html += titlebar('Cash conversion',link(c['source'],'Cash flow statement ↗'),'cash-flow')
    html += f'<p>{c["period"]} ending {c["ending"]} · {c["currency"]}. Subtract gross capital expenditures from operating cash flow before acquisitions. Conversion divides that result by net income.</p>'
    html += metrics([('Operating cash', money(op,unit), 'Reported inflow' if op>=0 else 'Reported outflow'),
                     ('Capital spending',money(spend,unit),'Gross purchases'),('Cash after capex',money(after,unit),'Calculated'),
                     ('Conversion',pct(100*after/ni) if ni>0 else '—', 'Net income '+money(ni,unit) if ni>0 else 'Net loss for period')])
    return html


def valuation(t):
    f,v,a = FIN[t], Q[t], stocks[t]['annual_estimate']
    pe = f['historical_pe']
    html = titlebar('Valuation & estimates',link(f['ratio_source'],'Historical ratios ↗'),'valuation')
    if pe:
        values = list(pe.values())
        html += f'<p>Trailing P/E is {multiple(v["trailing_pe"])}. Positive fiscal year-end observations range from {multiple(min(values))} to {multiple(max(values))}, with a median of {multiple(median(values))}. Forward P/E uses estimated earnings.</p>'
        html += '<div class="bands">'+''.join(f'<div class="panel"><small>{k}</small><b>{multiple(n)}</b></div>' for k,n in pe.items())+'</div>'
    else:
        html += '<p>No positive year-end P/E observations in the available series.</p>'
    unit = v['estimate_currency']
    html += f'<p>FY{a["fiscal_year"]} analyst sales estimate <strong>{money(a["sales_m"],unit)}</strong> · {a["currency"]}. '
    if 'previous_sales_m' in a:
        html += f'The {OLD_DATE} snapshot was {money(a["previous_sales_m"],unit)}. '
        html += f'Change of {money(a["change_m"],unit)}.' if a['change_m'] else 'Unchanged at the displayed precision.'
    else:
        html += 'No comparable earlier observation.'
    html += ' '+link(a['source'],'Forecast ↗')+'</p>'
    if a['note']:
        html += '<p>'+esc(a['note'])+'</p>'
    if v['forward_pe']:
        html += '<h3>Price sensitivity</h3><p>These illustrations vary the implied forward EPS and the multiple paid for it. They exclude dividends and fees. They carry no assigned probabilities.</p>'
        scenarios = []
        for label, earnings, rerate in [('Bear',.8,.8),('Base',1,1),('Bull',1.1,1.2)]:
            px = v['last']*earnings*rerate
            scenarios.append([label, pct((earnings-1)*100),multiple(v['forward_pe']*rerate),f'${px:,.2f}',pct((px/v['last']-1)*100)])
        html += table(['Case','EPS shift','P/E','Implied USD','vs close'], scenarios,'Illustrative valuation scenarios')
    return html


def assessment(t):
    r = REV[t]
    g = r['guidance_check']
    html = titlebar('Conviction review',link('/stock-screen#review-'+t,'Full scorecard →'),'conviction')
    html += f'<div class="panel assessment"><h3>{esc(r["headline"])}</h3><p>{esc(r["score_rationale"])}</p>'
    html += '<h3>Management guidance</h3>'
    html += f'<p>Next-quarter revenue midpoint <b>{money(g["next_quarter_midpoint_m"],g["currency"])}</b>. {esc(g["interpretation"])}</p>'
    if t in B['rankings']['research_priority']:
        p = B['valuation_checks'][t]['sensitivity']['price_at_16x']
        html += f'<p><strong>Entry blocked</strong> · The ${Q[t]["last"]:.2f} close exceeds the ${p:.2f} review level at 16× forward EPS. The level moves with earnings estimates.</p>'
    elif not r['meets_score_threshold']:
        html += '<p>The score falls below the 82-point minimum for a new entry.</p>'
    else:
        html += '<p>The score clears 82. The stock remains outside the three research priorities and has no approved entry.</p>'
    html += '</div>'+notes([('What to watch',esc(r['upgrade_test'])),('Downside risk',esc(r['downside_test'])),('Filing analysis',esc(r['cash_quality']))])
    html += titlebar('Score history',link('/methodology','How scoring works →'))
    series = stocks[t]['score_history']
    rows = [[a['as_of']]+[a['factors'][k] for k in LABELS]+[f'<b>{a["factors"]["total"]}</b>'] for a in reversed(series)]
    html += table(['Review']+list(LABELS.values())+['Total'], rows,'Editorial score history')
    if t=='AVGO':
        html += '<p>On December 17, the audited 10-K raised evidence by one point. Customer financing exposure reduced financial quality by one. The total stayed at 81.</p>'
    html += sourcebar(r['sources'])
    return html


def profile(t):
    s, v = stocks[t], Q[t]
    y = FIN[t]['quarters'][0]
    slug = SECTOR[t]
    title = t+' · '+name(t)
    desc = f'{name(t)} ({t}) quarterly results, cash flow, valuation and SEC filings. U.S. closing prices through {CLOSE}.'
    html = intro(sectorlink(slug), f'{t} <span>{esc(name(t))}</span>',
                 f'{link("/stocks","All companies")} &nbsp;/&nbsp; {esc(GROUPS[slug][0])} &nbsp;·&nbsp; CIK {s["cik"]} &nbsp;·&nbsp; {link(s["json"].replace(BASE,""),"JSON")} · '
                 f'{link(s["markdown"].replace(BASE,""),"Markdown")} · {link("/agents?ticker="+t,"Review with AI")}',savebutton(t))
    html += metrics([('U.S. close',f'${v["last"]:,.2f}',f'{change(v["change_percent"])} · {SHORT_CLOSE[:3]} {CLOSE[-2:]}'),
                     (y['period']+' sales',money(y['revenue_m'],currency(t)),pct(y['growth_pct'])+' YoY'),
                     ('Forward P/E',multiple(v['forward_pe']),'Analyst estimates'),
                     ('Conviction',str(s['score'])+' / 100' if s['score'] else 'Unscored',
                      ('No fresh entry' if not REV[t]['fresh_entry'] else 'Qualifying entry') if t in REV else ('10× research' if t in TEN else 'Comparison only'))])
    if t=='MU':
        html += '<a class="event-link panel" href="'+ARTICLE+'"><b>Micron FY27 Q1 earnings</b><span>Results vs guidance · December 18 filing →</span></a>'
    if t in REV:
        html += assessment(t)
    else:
        html += '<p class="coverage-note">This profile includes financial comparisons. A full six-factor review and entry decision are pending.</p>'
    html += trends(t) + valuation(t)
    if t in TEN:
        a = TEN[t]
        html += titlebar('Ten-year research',link('/long-term-research#comparison','Compare all ten →'),'scenario')
        html += f'<p>{esc(a["technology_thesis"])} A tenfold price increase at 25× earnings, a 20% net margin and 2% annual dilution requires ${a["required_revenue_b"]:.2f}B of annual sales by 2036. {esc(a["failure"])}</p>'
        html += sourcebar(a.get('filing_links',{}))
    if s['news']:
        html += titlebar('Industry evidence')
        html += ''.join('<p class="newsline">'+link(n['url'],n['publisher']+' · '+n['date'])+' &nbsp; '+esc(n['signal'])+'</p>' for n in s['news'])
    html += titlebar('SEC filing watch',link(s['filings_url'],'EDGAR ↗'),'filings')
    recent = s['latest_filing']
    html += f'<p>Latest tracked filing as of {recent["checked_at"][:10]} · {link(recent["url"], recent["form"])} filed {recent["date"]}. {link(WEEK_PATH+"#scope","Forms checked")}</p>'
    html += f'''<div class="panel filing-watch" data-filings="{t}" data-cutoff="{CUT}">
    <p>Check the SEC for new or amended filings since this review. A new filing requires a separate review before it changes a score.</p>
    <button class="outline" hidden>Check latest filings</button><div aria-live="polite"></div></div>'''
    html += titlebar('Price history',link(v['source_url'],'Price source ↗'))
    week = s['weekly_review']
    html += f'<p>{link(WEEK_PATH+"#week-"+t,"Week to "+SHORT_CLOSE)} · {week["week_pct"]:+.2f}% over five sessions · {week["vs_soxx_pp"]:+.2f} percentage points vs SOXX. Volume on {SHORT_CLOSE} was {week["relative_volume"]:.2f}× the prior 20-session average.</p>'
    price = PRICES[t]
    html += '<details class="panel disclosure"><summary>Daily U.S. closes and volume · '+price['dates'][0]+' to '+CLOSE+'</summary>'
    html += table(['Session','USD close','Shares traded'],[[d,f'${p:,.2f}',f'{vol:,}'] for d,p,vol in reversed(list(zip(price['dates'],price['close'],price['volume'])))],'Regular closes')+'</details>'
    html += sourcebar({'Valuation':v['valuation_source_url'],'Sector comparison':'/sectors/'+slug,'Research archive':'/history','Data dictionary':'/data'})
    terms = ' '.join([y['period'], 'fy'+y['period'][-2:], 'fy'+y['period'][-4:], GROUPS[slug][0], *s['exposure'], 'earnings SEC 10-Q 10-K filings revenue EPS',
                      {'TSM':'TSMC Taiwan ADR', 'MU':'Micron DRAM HBM NAND', 'AVGO':'Broadcom guarantees', 'NVDA':'Nvidia GPU'}.get(t,'')])
    page('/stocks/'+t.lower(),title,desc,html,'Company',{'about':{'@type':'Corporation','name':name(t),'tickerSymbol':t}},
         terms,V+'stocks/'+t+'.json')


def comparison(tickers, interactive=False):
    rows = []
    for t in tickers:
        s, v = stocks[t], Q[t]
        y, c = FIN[t]['quarters'][0], FIN[t]['cash_flow']
        conversion = c['cash_after_capex_m']/c['net_income_m']*100 if c['net_income_m']>0 else None
        cells = [stocklink(t)+'<small>'+esc(name(t))+'</small>',
                 f'${v["last"]:,.2f}<small>{change(v["change_percent"])}</small>',
                 pct(y['growth_pct'])+'<small>'+y['period']+'</small>',pct(y['operating_margin_pct']),
                 pct(conversion)+'<small>'+c['ending']+'</small>',multiple(v['forward_pe']),s['score'] or '—']
        attrs = f' data-ticker="{t}" data-industry="{SECTOR[t]}" data-level="{s["coverage"]}"'
        if t in TEN:
            attrs += ' data-ten'
        if interactive:
            cells.append(savebutton(t))
        rows.append((attrs,cells))
    head = ['Company','Close','Sales YoY','Op. margin','Cash / profit','Fwd P/E','Score']
    html = table(head+(['Watch'] if interactive else []),rows,'Company comparison','id="peers"')
    return html + '''<p class="fine">Growth and operating margin use each company’s latest fiscal quarter in its reporting currency. Cash after gross capital spending is divided by net income over the latest available twelve-month period. Check the end month shown under each ratio. Camtek and Aehr use older full-year totals. A dash marks unavailable data, a loss that makes a ratio unhelpful, or an unscored stock.</p>'''


def directory():
    desc = f'Compare {len(stocks)} U.S.-listed semiconductor and infrastructure stocks across {len(GROUPS)} sectors. Prices reflect the {SHORT_CLOSE} close.'
    opts = ''.join(f'<option value="{slug}">{esc(group[0])}</option>' for slug,group in GROUPS.items())
    html = intro('Research directory','Companies',desc)
    html += f'''<div id="filters" hidden>
    <label>Find or compare<input type="search" placeholder="Try AMD vs NVDA" id="lookup"></label>
    <label>Sector<select id="industry"><option value="">All sectors</option>{opts}</select></label>
    <label>Coverage<select id="level"><option value="">All companies</option><option value="scored">Scored</option><option value="ten_year">10× research</option><option value="comparison">Comparison only</option></select></label>
    <button class="outline" aria-pressed="false" id="saved-only">Saved</button><button id="clear-filters">Reset</button>
    </div><p class="fine" id="result-count" aria-live="polite"></p>'''
    html += comparison(list(REV)+sorted(set(stocks)-set(REV)), True)
    html += sourcebar({'Sector comparisons':'/sectors','Rating history':'/history','Saved list stays in this browser':'/methodology#privacy'})
    page('/stocks','Companies',desc,html,'Directory',terms='watchlist research compare stocks peers saved')


def sectors():
    desc = 'Compare U.S.-listed companies by business line, revenue growth, margins and valuation. Each company appears in one primary group.'
    body = intro('Industry comparisons','Semiconductor sectors',desc)
    cards = ''
    for slug,(label,tickers,comment) in GROUPS.items():
        ts = tickers.split()
        growth = median([FIN[t]['quarters'][0]['growth_pct'] for t in ts])
        pes = [Q[t]['forward_pe'] for t in ts if Q[t]['forward_pe']]
        margin = median([FIN[t]['quarters'][0]['operating_margin_pct'] for t in ts])
        growthbar = min(100,abs(growth)/4)
        cards += f'''<a class="sector-card panel" href="/sectors/{slug}"><div class="lib-row"><h2>{esc(label)}</h2>{icon('ArrowUpRight')}</div>
        <p>{" · ".join(ts)}</p><div class="lib-row"><b>{pct(growth)}</b><small>Median sales growth</small></div>
        <div class="meter"><i style="width:{growthbar:.2f}%"></i></div></a>'''
        detail = intro(link('/sectors','All sectors'),esc(label),esc(comment))
        detail += metrics([('Companies',len(ts),'U.S. listings'),('Sales growth',pct(growth),'Median YoY'),
            ('Operating margin',pct(margin),'Median quarter'),('Forward P/E',multiple(median(pes)),f'Median of {len(pes)}')])
        detail += titlebar('Peer comparison',link('/stocks?sector='+slug,'Filter companies →')) + comparison(ts)
        detail += '<p class="fine">Group medians give each company equal weight. The sample is selective. Business mix and fiscal calendars vary.</p>'
        if slug=='memory':
            detail += titlebar('Earnings evidence')+'<p>'+link(ARTICLE,'Micron FY27 Q1 · Sales, margin and next-quarter guidance →')+'</p>'
        detail += sourcebar({name(t):'/stocks/'+t.lower() for t in ts})
        page('/sectors/'+slug,label,comment,detail,'Sector',terms=tickers)
    body += '<div class="sector-grid">'+cards+'</div><p class="fine">Median year-over-year change in reported quarterly sales, using local currencies. The scale runs from 0% to 400%. Groups represent selected companies.</p>'
    page('/sectors','Semiconductor sectors',desc,body,'Sectors')


def rankings():
    desc = 'Review 12 semiconductor stocks, see which scores moved and check the evidence behind each change.'
    html = intro('Conviction scores','Research rankings',desc)
    html += '<p>'+B['rankings']['actionable_status']+' '+link('/stock-screen#scores','Open the interactive scorecard →')+'</p>'
    rows = []
    for t,r in REV.items():
        rows.append([stocklink(t),r['score'],f'{r["change"]:+d}',multiple(Q[t]['forward_pe']),
                     'Above 16×' if t in B['rankings']['research_priority'] else ('Below 82' if r['score']<82 else 'Outside top three'),esc(r['headline'])])
    html += table(['Ticker','Score','Change','Forward P/E','Entry check','Company evidence'],rows,'Conviction rankings')
    html += titlebar('Factor changes',link('/data/v1/changes.json','Change log ↗'))
    html += '<p>Two reviews are shown. A change to a factor can leave the total unchanged.</p>'
    rows = [[a['observed_at'][:10],stocklink(a['ticker']),', '.join(LABELS[k]+' '+format(v,'+d') for k,v in a['factor_changes'].items()),
             str(a['previous_score'])+' → '+str(a['score']),link(a['snapshot'],'Snapshot')] for a in changes if a['type']=='editorial_review']
    html += table(['Reviewed','Ticker','Factor changes','Total','Source'],rows,'Factor changes')
    html += sourcebar({'Entry rules':'/methodology','Historical comparisons':'/history','All companies':'/stocks'})
    page('/rankings','Research rankings',desc,html,terms='conviction scores changes evidence',dataset=V+'rankings.json')


def evidence():
    e = EVENT_MU
    title = 'Micron FY27 Q1 earnings'
    desc = 'Micron reported $63.613B of revenue and $41.19 in GAAP diluted EPS for the quarter ended December 3, 2026. Both exceeded the prior guidance range.'
    html = intro('Earnings review · '+stocklink('MU'),title,desc)
    html += '<p>SiliconScope · Published December 20, 2026 · '+link('/'+EVENT,'Evidence record r1')+'</p>'
    html += titlebar('Reported results vs prior guidance')
    html += table(['Metric','Prior midpoint','Reported','vs midpoint','Q2 guidance'],[
        ['Sales','$61.50B','$63.613B','+3.44%','$68B ± $1.5B'],
        ['GAAP diluted EPS','$37.84','$41.19','+8.85%','$43.15 ± $1.00']],'Micron FY2027 Q1 results and Q2 outlook')
    html += '<p>Q1 sales exceeded the high end by $613M. The midpoint for Q2 calls for a further 6.9% increase. Operating income was $52.763B, or 82.9% of sales. Net income was $47.211B. The quarter included $1.54B in net investment gains. Micron separately reported non-GAAP EPS of $39.93.</p>'
    html += titlebar('Why NAND sales rose as shipments fell')
    html += '<p>Micron reported $46.497B of DRAM sales and $16.595B of NAND sales, or 73.1% and 26.1% of revenue. Other products accounted for $521M. Compared with Q4, DRAM revenue rose 17% as both prices and bit shipments increased. NAND sales rose 18% despite a low-single-digit decline in bits shipped because prices rose just over 20%.</p>'
    html += '<p>Data-center SSD revenue approached $13B, up about 30% from the preceding quarter. Those sales are included in NAND and account for more than three quarters of its revenue. Watch whether higher shipment volumes can sustain growth if contract prices soften.</p>'
    html += sourcebar({'10-Q · revenue by technology and MD&A':WEEK['sources']['mu'],
                       'Earnings slides · page 12':WEEK['sources']['micron']})
    html += titlebar('How much growth is already expected?')
    html += '<p>Subtract Q1 revenue and the Q2 midpoint from each annual estimate, then divide by two. The higher forecast adds $965M to the average quarterly sales required in the second half.</p>'
    html += table(['Estimate observed','FY27 sales','Required Q3–Q4 average','Above Q2 midpoint'],[
        ['Dec 17 · before release','$275.71B','$72.0485B','5.95%'],
        ['Dec 20 · after release','$277.64B','$73.0135B','7.37%']],'Annual sales bridge')
    html += notes([
        ('Cash generation',REV['MU']['cash_quality']),
        ('Memory demand','Micron flagged weaker consumer demand in China. Compare NAND pricing with bits shipped and track HBM contracts separately. Rising prices can temporarily conceal weaker shipments.'),
        ('Editorial decision','The fundamentals score rose from 21 to 23. At 80 out of 100, MU remains below the entry threshold of 82. The share price fell 6.22% to $806.37 on December 18.')])
    html += titlebar('Filing timeline')
    html += '<p>Times reflect SEC acceptance in Eastern time. The 10-Q arrived after the release and carries a next-day filing date. The original premarket snapshot remains available.</p>'
    html += table(['Filing','Accepted ET','Filing date','Accession'],[
        [link(s['document_url'],s['form']),s['accepted_at'][:19].replace('T',' '),s['filed_on'],link(s['index_url'],s['accession'])]
        for s in [e['sources'][k] for k in ('prior_outlook','release','quarterly_filing')]], 'SEC filing metadata')
    html += sourcebar({'Original review':'/'+V+'snapshots/2026-12-17.json','Issuer release':REV['MU']['sources']['Results'],
                       'Memory pricing':REV['MU']['sources']['Memory pricing'],'Analyst estimate':Q['MU']['forecast_url'],
                       'Micron profile':'/stocks/mu','Stock price':Q['MU']['source_url']})
    page(ARTICLE,title,desc,html,'Earnings',
         {'@type':'Article','headline':title,'datePublished':SCORE_CUT,'author':{'@type':'Organization','name':'SiliconScope','url':BASE+'/'}},
         'MU Micron FY2027 Q1 10-Q guidance actual results EPS forecast',EVENT)


def resources():
    desc = 'Read the rules behind conviction scores, valuation checks, company coverage and historical returns.'
    html = intro('Research standards','Methodology',desc)
    html += titlebar('What a score means')
    html += '<p>Scores rank the research team’s conviction on a 100-point scale. An 82 does not imply an 82% probability of success. The coverage list is selective, and unscored companies receive no implied rating. Equal scores are ordered by lower forward P/E.</p>'
    criteria = ['Reported growth, margin and guidance relative to expectations','Changes to orders, demand and the earnings outlook',
                'Competitive position and supplier alternatives','Price paid for estimated earnings and risk of disappointment',
                'Collections, leverage, concentration and funding exposure','Source quality, filing status and material uncertainties']
    html += table(['Factor','Maximum','What we assess'],[[LABELS[k],v,criteria[i]] for i,(k,v) in enumerate(D['weights'].items())],'Factor weights')
    html += titlebar('Entry rules')
    html += '<p>Version '+esc(D['methodology_version'])+'. The three highest-ranked stocks receive a 16× forward earnings review level. Multiply the closing price by 16 and divide by forward P/E. The level can move even when the quote holds steady.</p>'
    html += '<ul>'+''.join('<li>'+esc(x.replace('; ','. '))+'</li>' for x in D['hard_gates'])+'</ul>'
    html += titlebar('Financial comparisons')
    html += notes([('Reported figures','Quarterly income and standardized annual or trailing cash flow come from the linked financial statements. Values are rounded. The filing review may cover a shorter period. TSM reports in TWD and ASML reports in euros.'),
                   ('Expectations','We label management guidance separately from analyst estimates. Revision history starts at the first saved observation. Data providers may revise past figures. Fiscal year-end P/E observations exclude negative or unavailable readings.'),
                   ('Historical outcomes','The archive tracks review prices against split-adjusted closes and two funds. Windows still in progress stay blank. Watchlist entries do not establish trades, portfolio weights or realized returns.')])
    html += titlebar('Sources and corrections')
    html += '<p>Issuer reports and filed statements take priority over news coverage. Reconcile conflicting data before scoring. Each event correction gets a new revision with a link and explanation. Dated snapshots stay unchanged. '+link('https://github.com/renqipan/stocks_pick_USA/issues','Report a data issue')+'.</p>'
    html += '<h3 id="privacy">Saved stocks</h3><p>Saved symbols are stored locally in this browser. Clear a saved symbol by selecting it again. Clearing browser storage also clears the list. A shared comparison URL includes the selected tickers.</p>'
    page('/methodology','Methodology',desc,html)
    title = 'Research data & API'
    desc = 'Machine-readable financials, issuer guidance, sales estimates and editorial scores for 29 U.S.-listed semiconductor and infrastructure companies.'
    html = intro('Agent access',title,desc)
    routes = [('manifest.json','Coverage, CIKs, dates, missing fields and links'),
              ('search.json','Research index with canonical URLs and Markdown briefs'),
              ('reviews.json','Claims, evidence and review questions for every company'),
              (WEEK_FILE.removeprefix(V),'Weekly returns, relative volume, latest SEC forms and news sources'),
              ('stock.schema.json','JSON Schema for a company record'),
              ('stocks/MU.json','Micron financials and review'),('events/MU/FY27Q1/r1.json','Fixed Micron earnings record, SEC accessions and formulas'),
              ('changes.json','Score, factor and estimate changes, including unchanged totals'),('rankings.json','Current score breakdowns'),
              ('history.json','Historical watchlists and comparisons'),(snapshot(OLD),'Previous research snapshot'),
              (snapshot(B),'Current dated snapshot')]
    if REVISION:
        html += '<p>Revision '+str(REVISION['number'])+' · '+esc(REVISION['reason'])+' '+link(REVISION['previous'],'Previous version')+'</p>'
    html += titlebar('Public files',link('/feed.xml','Subscribe via RSS ↗'))
    html += table(['Resource','Contents'],[[link('/'+V+p,'/'+V+p),d] for p,d in routes],'Machine-readable resources')
    html += '<p>Use uppercase tickers in JSON paths and lowercase in company page URLs. Start with the manifest, then request a single stock. The complete '+link('/market_feed.json','market report')+' remains available.</p>'
    html += titlebar('Read-only tools')
    html += f'''<p>Connect an MCP client to <code>{BASE}/api/mcp</code> over Streamable HTTP. No key is required. Use <code>search</code> and <code>fetch</code> for documents, or <code>get_coverage</code>, <code>get_stock</code>, <code>get_changes</code> and <code>get_history</code> for structured data. {link("/agents","AI research desk")} · {link("https://github.com/renqipan/stocks_pick_USA/blob/main/tools/MCP.md","Example requests ↗")}</p>
    <pre>GET /data/v1/stocks/MU.json
GET /api/filings?ticker=MU
get_stock({{"ticker":"MU"}})</pre>
    <p>The filings endpoint retrieves recent SEC submissions on demand with a 15-minute cache. If unavailable, check EDGAR directly. Only a reviewed update changes the published snapshot.</p>'''
    html += titlebar('Data dictionary')
    html += table(['Fields','Meaning'],[
     ['research_cutoff · as_of','Editorial cutoff with UTC offset and local review date. Updates are event-driven. The latest close is '+CLOSE+'.'],
     ['weekly_review · latest_filing','Price returns exclude dividends. Relative volume compares the last session with the prior 20. The SEC check covers selected forms and amendments. See the '+link(WEEK_PATH,'weekly review')+'.'],
     ['score_cutoff','When we reviewed the six factors. News can be newer than the scores and analyst estimates.'],
     ['sector · exposure','One primary comparison group per company and one or more supply-chain layers. The manifest links to the latest dated revision.'],
     ['quote · price_history','Regular closes in USD per listed share or ADR. Forward P/E uses estimated EPS. Trailing P/E uses prior earnings.'],
     ['financials.quarters','Reported fiscal periods in reverse order. Amounts ending in _m are millions in financials.currency. EPS is per share. Percentages use percentage units.'],
     ['financials.cash_flow','TTM or full fiscal year. Cash after capex equals operating cash flow less gross capital expenditures. The company may define adjusted free cash flow differently.'],
     ['review.guidance_check','Management midpoint, annual analyst sales estimate and calculated run rate. Read currency and estimate_currency separately.'],
     ['annual_estimate','Fiscal-year analyst estimate and the latest comparable prior observation where available. Observation time may differ from the original publication time.'],
     ['score · score_history','Editorial points and factor history by review date. Unreviewed or unavailable values are null or listed under missing.'],
     ['events · sources','Source IDs resolve to records with filing links and timestamps. First public release times may be unknown. Derived values refer to inputs by ID.']],'Data dictionary')
    html += '<h3>Reuse and corrections</h3><p>Link to the dated source, issuer, reporting period and observation type when citing a figure. Third-party material remains subject to its original terms. No separate redistribution rights are granted. '+link('/methodology','Review and correction policy →')+'</p>'
    html += titlebar('Ticker files')+sourcebar({t:'/'+V+'stocks/'+t+'.json' for t in stocks})
    page('/data',title,desc,html,'Documentation',{'@type':'Dataset','creator':{'@type':'Organization','name':'SiliconScope'},
        'distribution':[{'@type':'DataDownload','encodingFormat':'application/json','contentUrl':BASE+'/'+V+p,'name':d} for p,d in routes]})


def logo(t):
    asset = 'assets/companies/'+t.lower()+'.webp'
    if (ROOT/asset).exists():
        return f'<span class="company-logo"><img alt="" height="36" width="36" src="/{asset}"></span>'
    return f'<span class="company-logo monogram">{t}</span>'


def overview():
    idx = B['quote_source']['index_context']['indices']
    html = f'''<div id="top" class="page" data-label="Overview">
      <div class="hero">
        <div class="hero-art"><img src="/assets/processor.webp" width="2021" height="778" fetchpriority="high" alt=""></div>
        <div class="shell hero-body">
          <div class="edition"><span><i></i>Market brief</span><time datetime="{DATE}">{LONG_DATE}</time></div>
          <h1>Semiconductor<br>Market Intelligence</h1>
          <p>Compare earnings, valuations and cash flow across {len(stocks)} U.S.-listed companies, from chip design to manufacturing.</p>
          <div class="hero-actions"><a class="button primary" href="/stocks">Explore companies {icon('ArrowRight')}</a>
          <a class="hero-link" href="/stock-screen">Stock screen {icon('ArrowUpRight')}</a></div>
        </div>
      </div>
      <div class="shell"><section class="indices" aria-label="Market closes for {CLOSE}">'''
    for i in idx:
        html += f'''<a class="index-card panel" data-closes="{' '.join(map(str,i['closes']))}" data-dates="{' '.join(i['dates'])}" href="{esc(i['source_url'])}">
        <span class="index-title">{esc(i['index'])}</span><span class="index-number">{i['end_close']:,.2f}</span>
        {change(i['daily_change_percent'])}<span class="spark" aria-hidden="true"></span></a>'''
    html += f'''</section>
    <div class="quick"><span>{SHORT_CLOSE} close · Reviewed {CUT[11:16]} Shanghai</span><div>{link(WEEK_PATH,'Weekly review')}{link('/sectors','7 sectors')}{link('/rankings','12 scores')}{link('/history','Research history')}{link('/data','Data & API')}{link('/agents','AI research desk')}</div></div>
    <div class="overview-grid"><section id="updates"><div class="block-head"><h2>Latest updates</h2>
    <a class="see-more" href="/news">All news {icon('ArrowRight')}</a></div><div class="panel stories">'''
    for a in WEEK['news'][:4]:
        tag = a['category']
        t = a['tickers'][0]
        headline = a['title']
        html += f'''<details class="story"><summary>{logo(t)}
        <span class="story-body"><span class="metadata"><strong>{t}</strong><span>{tag}</span><time datetime="{a['date']}">{date.fromisoformat(a['date']).strftime('%b %d')}</time></span>
        <span class="headline">{esc(headline)}</span></span>{icon('ChevronDown')}</summary>
        <div class="story-text"><p>{esc(a['signal'])}</p><p>{link(a['url'],'Source')} · {link(ARTICLE,'Earnings analysis') if t=='MU' else link('/stocks/'+t.lower(),'Company research')}</p></div></details>'''
    html += f'''</div></section>
    <section><div class="block-head"><h2>Top-ranked stocks</h2><a class="see-more" href="/rankings">View all {icon('ArrowRight')}</a></div>
    <div class="panel leaders"><div class="leader column-head"><span>Company</span><span>{SHORT_CLOSE[:3]} {CLOSE[-2:]} close</span><span>Score</span></div>'''
    for t in list(REV)[:5]:
        html += f'''<a class="leader" href="/stocks/{t.lower()}"><span class="identity">{logo(t)}<span><b>{t}</b><small>{esc(REV[t]['company'])}</small></span></span>
        <span class="price">${Q[t]['last']:,.2f}{change(Q[t]['change_percent'])}</span><span class="score">{REV[t]['score']}<small>/100</small></span></a>'''
    html += '''</div></section></div><section class="snapshots"><h2>Sector snapshot</h2><div class="cards-3">'''
    for target,symbol,label,value,detail in [('#capital','Cloud','Big Four capex','$720B–$740B','Combined 2026 spending plans. Lease definitions vary.'),
       ('#chain','Cpu','2026 chip equipment','$182B','SEMI forecasts 35.1% growth from last year.'),
       ('#today','Gauge','Market risk','74 <small>/ 100</small>','Six sessions above the SOX low. All three leaders exceed the 16× review level.')]:
        html += f'<a class="stat panel" href="{REPORTS[target[1:]][0]}"><div class="kicker">{icon(symbol)} {label} {icon("ArrowUpRight")}</div><strong>{value}</strong><p>{detail}</p></a>'
    html += '</div></section></div></div>'
    return html


def weekly_review():
    market, breadth, sources = WEEK['market'], WEEK['breadth'], WEEK['sources']
    html = intro('Week ending December 18, 2026', WEEK_TITLE,
                 'Every company we track rose for the week. By Friday, gains had narrowed to 16 stocks, and memory suppliers were among the weakest performers.')
    html += metrics([
        ('Median stock',f'{breadth["week"]["median_pct"]:+.2f}%','29 U.S. listings'),
        ('SOXX',f'{market["SOXX"]["week_pct"]:+.2f}%','Semiconductor ETF'),
        ('SPY',f'{market["SPY"]["week_pct"]:+.2f}%','S&P 500 ETF'),
        ('Ahead of SOXX',f'{breadth["week"]["beat_soxx"]} / 29','Five trading sessions')])
    html += titlebar('A few large gains lifted the average',link('/markets','All closing prices →'))
    html += f'''<p>From December 11 to 18, {stocklink("ALAB")} gained 28.63%, {stocklink("AEHR")} rose 27.38% and {stocklink("AMD")} advanced 22.02%. The average gain of 11.89% beat SOXX, but the median lagged it by 1.97 percentage points. All 29 beat SPY on a price basis.</p>
    <p>The starting date matters. {stocklink("CRDO")} rose 15.86% over five sessions and still finished 13.03% below November 19. {stocklink("COHR")} led over the longer period with a 36.48% gain.</p>'''
    html += titlebar('What changed for chip suppliers',link('/news','Industry news →'))
    html += notes([
        ('Foundry capacity',
         f'{link(sources["az"],"Axios")} reports that Phoenix could double its supplier count in five years. {link(sources["tsmc"],"TSMC")} has broken ground on its fifth Arizona fab. Track tool installation separately from orders for its Texas project.'),
        ('Memory demand',
         f'{link(sources["mu"],"Micron’s 10-Q")} shows higher prices lifted NAND sales even as shipments fell. {link(sources["micron"],"Data-center SSDs")} accounted for more than 75% of NAND revenue. Check whether units recover if pricing softens.'),
        ('AI competition',
         f'{link(sources["huawei"],"Reuters")} reports a 2027 Huawei target above two million AI chips. Access to memory and leading-edge manufacturing limits how much of that target can translate to competition for NVIDIA.')])
    html += titlebar('Five-session returns',link('/'+WEEK_FILE,'Evidence JSON'),'returns')
    html += f'''<p>Companies ranked by price change from the December 11 close to December 18. The 20-session comparison starts at the November 19 close. Returns exclude dividends. The SOXX column shows the weekly difference in percentage points.</p>
    <p>Friday volume reached 3.54× the prior 20-session average for {stocklink("TXN")} and 2.93× for {stocklink("AVGO")}. December 18 was a {link(sources["nyse"],"quarterly derivatives expiration")}, which can raise trading activity. Share volume alone cannot tell us who was buying.</p>'''
    rows = []
    largest = max(abs(row['week_pct']) for row in market.values())
    for ticker, row in market.items():
        label = stocklink(ticker) if ticker in stocks else ticker
        bar = f'<span class="period-bar"><i style="width:{100*abs(row["week_pct"])/largest:.2f}%"></i><b>{row["week_pct"]:+.2f}%</b></span>'
        cells = [label, link(row['source_url'],f'${row["close_usd"]:,.2f}'), change(row['session_pct']), bar,
                 f'{row["vs_soxx_pp"]:+.2f} pp' if ticker!='SOXX' else 'Benchmark',
                 f'{row["sessions_20_pct"]:+.2f}%',f'{row["relative_volume"]:.2f}×']
        rows.append((f' id="week-{ticker}"',cells))
    html += table(['Ticker','Dec 18 close','Friday','5 sessions','vs SOXX','20 sessions','Volume'],rows,
                  'Weekly and 20-session price returns with relative volume')
    html += '<p class="fine">Select a closing price for its Stock Analysis history. Volume compares Friday’s share count with the average for November 19 through December 17. Both ETFs are shown for comparison and excluded from the breadth figures.</p>'
    html += titlebar('Filing check and research decisions',link('/rankings','Conviction scores →'),'scope')
    html += f'''<p>We checked SEC submission records for all 29 issuers on December 20 in Shanghai. The check covers Forms 10-K, 10-Q, 8-K, 20-F and 6-K and their amendments. Each company profile links to its latest matching filing.</p>
    <p>{link(sources["kla"],"KLA’s December 18 filing")} covers an audit committee appointment. {link(sources["booker"],"Sen. Cory Booker")} requested answers from NVIDIA by January 3, 2027. Neither update changes our earnings assumptions. The 12 scores stand, and the three research priorities remain above the 16× forward earnings review level.</p>'''
    page(WEEK_PATH,WEEK_TITLE,WEEK_DESC,html,'Weekly review',
         {'@type':'Article','headline':WEEK_TITLE,'datePublished':WEEK['research_cutoff'],
          'author':{'@type':'Organization','name':'SiliconScope','url':BASE+'/'},
          'citation':[sources[k] for k in ('az','tsmc','mu','micron','huawei','nyse','kla','booker')]},
         'weekly breadth closing prices relative volume semiconductor shares SOXX SPY returns',WEEK_FILE)


def updated_news(fragment):
    """Merge the new sourced reports with the earlier news in publication order."""
    cards = []
    for item in WEEK['news']:
        cards.append(f'''<article class="news-card">
          <h3><a href="{esc(item['url'])}">{esc(item['title'])}{icon('ArrowUpRight')}</a></h3>
          <p class="kicker"><time datetime="{item['date']}">{item['date']}</time> · {esc(item['publisher'])} · {esc(item['category'])}</p>
          <p>{esc(item['signal'])}</p>
        </article>''')
    original = list(re.finditer(r'<article class="news-card">.*?</article>',fragment,flags=re.S))
    cards.extend(match[0] for match in original)
    cards.sort(key=lambda card: re.search(r'<time datetime="([^"]+)"',card)[1],reverse=True)
    return fragment[:original[0].start()]+'\n        '.join(cards)+fragment[original[-1].end():]


def markets():
    html = f'''<section id="prices" class="page shell report" data-label="Markets">
    <header class="page-head"><div class="edition"><span><i></i>Closing data</span><time datetime="{DATE}">Reviewed {DATE}</time></div>
    <h2>Market prices</h2><p>{SHORT_CLOSE} regular session. Stocks and ETFs are quoted in U.S. dollars. Index levels are local closes.</p></header>'''
    rows = [[link(a['source_url'],a['index']), f'{a["end_close"]:,.2f}',change(a['daily_change_percent']),pct(a['change_percent'])]
            for a in B['quote_source']['index_context']['indices']]
    html += table(['Index','Close','Session','Since Dec 4'],rows,'Market closes').replace('grid-table panel','grid-table panel index-table')
    gain = sum(Q[t]['change_percent']>0 for t in stocks)
    html += f'<p class="thesis">{gain} of {len(stocks)} stocks advanced on Friday. Over five sessions all 29 rose, with a median gain of 9.24%. SOXX gained 11.21% and SPY gained 3.13% before dividends. {link(WEEK_PATH,"Weekly review and volume comparison →")}</p>'
    html += '<h3>Stock and ETF prices</h3><div class="quote-grid">'
    for t,q in Q.items():
        url = '/stocks/'+t.lower() if t in stocks else q['source_url']
        w = WEEK['market'][t]
        html += f'''<article id="quote-{t}" class="quote-card"><div class="quote-symbol">{link(url,t)}</div>
        <div class="quote-price">${q["last"]:,.2f}</div>{change(q["change_percent"])}
        <div class="quote-period"><span>5 sessions</span><b>{w["week_pct"]:+.2f}%</b></div>
        <div class="quote-period"><span>20 sessions</span><b>{w["sessions_20_pct"]:+.2f}%</b></div></article>'''
    return html+'</div></section>'



def publish_reports(sections):
    """Give each report a canonical document while preserving the original hash links."""
    for key, (path, title, description) in REPORTS.items():
        fragment = sections[key]
        assert f'id="{key}"' in fragment
        fragment = fragment.replace('<h2>', '<h1>', 1).replace('</h2>', '</h1>', 1)
        fragment = fragment.replace('href="#news"', 'href="/news"')
        group = unescape(re.search(r'data-label="([^"]+)"', fragment)[1])
        # Keep the cross-report search useful even when other reports aren't loaded.
        def index_entry(match):
            entry = match[0]
            title_html = re.search(r'<(?:td|h3|strong)\b[^>]*>(.*?)</(?:td|h3|strong)>',entry,re.S)
            if not title_html:
                return entry
            def plain(html):
                return ' '.join(unescape(re.sub(r'<[^>]*>', ' ', html)).split())
            label = plain(title_html[1])
            if not label:
                return entry
            item_id = re.search(r'^[^>]*\bid="([^"]+)"',entry)
            if item_id:
                anchor = item_id[1]
            else:
                anchor = key+'-'+re.sub('[^a-z0-9]+','-',label.lower()).strip('-')
                entry = entry.replace('>',f' id="{anchor}">',1)
            catalog.append(dict(title=label,group=group,hash=path+'#'+anchor,
                                terms=(group+' '+plain(entry)).lower()))
            return entry
        if key == 'news':
            fragment = re.sub(r'<article class="news-card">.*?</article>',index_entry,fragment,flags=re.S)
        if key in ('capital','chain','longterm','prices'):
            fragment = re.sub(r'<tr\b[^>]*>\s*<td\b.*?</tr>',index_entry,fragment,flags=re.S)
        if key == 'today':
            for symbol, review in REV.items():
                catalog.append(dict(title=symbol+' · '+review['headline'],group='Conviction scores',
                                    hash=path+'#review-'+symbol,terms=' '.join([symbol,name(symbol),review['headline'],
                                    review['score_rationale'],review['downside_test'],review['upgrade_test'],review['cash_quality']]).lower()))
        if key == 'prices':
            for symbol in Q:
                catalog.append(dict(title=symbol,group=group,hash=path+'#quote-'+symbol,terms=(symbol+' price close markets').lower()))
        for anchor in re.findall(r'\bid="([^"]+)"',fragment):
            assert anchor not in legacy_routes, anchor
            legacy_routes[anchor] = path if anchor == key else path + '#' + anchor
        page(path,title,description,fragment,'Section',terms=group,dataset='market_feed.json')



def discovery():
    save(V+'search.json', dict(schema_version='1.0', **CONTEXT, documents=documents))
    write('catalog.js','window.researchCatalog = '+json.dumps(catalog,ensure_ascii=False,indent=2)+';\n' +
          'window.legacyReports = '+json.dumps(legacy_routes,indent=2)+';')
    write('robots.txt','User-agent: OAI-SearchBot\nAllow: /\n\nUser-agent: Googlebot\nAllow: /\n\nUser-agent: *\nAllow: /\n\nSitemap: '+BASE+'/sitemap.xml')
    write('sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+
          ''.join(f'<url><loc>{BASE+path}</loc><lastmod>{DATE}</lastmod></url>\n' for path in pages)+'</urlset>')
    guide = f"""# SiliconScope

> Research on {len(stocks)} U.S.-listed semiconductor and infrastructure companies. Research cutoff {CUT}. U.S. closing prices through {CLOSE}. Scores are editorial judgments.

## Start here

- [December 18 weekly review]({BASE}{markdown(WEEK_PATH)}) — Returns, share volume and filing updates.
- [AI research desk]({BASE}/agents) — Check one claim against dated evidence and report corrections.
- [Claims to review]({BASE}/data/v1/reviews.json) — Company questions, citation targets and source links.
- [Document index]({BASE}/data/v1/search.json) — Canonical pages, brief URLs and MCP document IDs.
- [Manifest]({BASE}/data/v1/manifest.json) — Company records, coverage gaps and publication dates.
- [Methodology]({BASE}/methodology) — Scoring rules and limitations.
- [Changes]({BASE}/data/v1/changes.json) — Filter the multi-review log by observed_at with its UTC offset.
- [RSS]({BASE}/feed.xml) — Research updates.
- [Read-only MCP]({BASE}/api/mcp) — Streamable HTTP POST. Use search and fetch for documents or get_stock for a ticker.

For citations, link to the canonical page and the underlying source. Include the period, units and observation type. Separate reported figures, estimates, scenarios and opinions.
"""
    for group, company in [('Research briefs', False), ('Company briefs', True)]:
        guide += f'\n## {group}\n\n'
        for path, title in pages.items():
            if path.startswith('/stocks/') == company:
                guide += f'- [{title}]({BASE}{markdown(path)}) — [HTML]({BASE}{path})\n'
    write('llms.txt', guide)
    items = [(WEEK_PATH,WEEK_TITLE,WEEK_DESC),
             (ARTICLE,'Micron FY27 Q1 earnings','Compare the guidance, reported results and revised annual estimates.'),
             ('/rankings','Conviction review · '+DATE,B['rankings']['actionable_status']),
             ('/history','Research history · '+DATE,'Compare previous research selections with SOXX and SPY.')]
    rss = '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>SiliconScope</title><link>'+BASE+'/</link><description>Semiconductor research and rating updates</description>'
    for path,title,desc in items:
        stamp = format_datetime(datetime.fromisoformat(RELEASE if path==WEEK_PATH else SCORE_CUT))
        rss += f'<item><title>{esc(title)}</title><link>{BASE+path}</link><description>{esc(desc)}</description><guid isPermaLink="false">{path}-{DATE}</guid><pubDate>{stamp}</pubDate></item>\n'
    write('feed.xml',rss+'</channel></rss>')


def main():
    import screen
    publish_data()
    evidence()
    weekly_review()
    directory()
    sectors()
    rankings()
    resources()
    tasks = agents.prepare(stocks, CONTEXT)
    save(V+'reviews.json', tasks)
    desc = 'Choose a company and copy a prompt to check its numbers against the sources. Connect an AI agent to search the full research library.'
    page('/agents', 'AI research desk', desc,
         intro('Agent tools', 'AI research desk', desc)+agents.desk(tasks, icon),
         'Documentation', terms='AI agents review prompt fact check MCP search fetch evidence Markdown corrections',
         dataset=V+'reviews.json')
    for t in stocks:
        profile(t)
    desc = 'Compare archived watchlist observations with SOXX and SPY. Historical entries are research references and do not establish trades.'
    page('/history','Research history',desc,intro('Dated archive','Research history',desc)+history.generate(ROOT,B),dataset=V+'history.json')
    coverage = (TOOLS/'coverage.html').read_text()
    for layer, tickers in LAYERS.items():
        marker = '@@'+layer+'@@'
        assert marker in coverage
        links = ', '.join(stocklink(t) if t in stocks else esc(t) for t in tickers)
        coverage = coverage.replace(marker, links or 'No direct selection')
    assert '@@' not in coverage
    sections = dict(today=screen.render(B), prices=markets(), longterm=(TOOLS/'longterm.html').read_text())
    for fragment in re.findall(r'<section\b.*?</section>', coverage, flags=re.S):
        sections[re.search(r'id="([^"]+)"',fragment)[1]] = fragment
    assert set(sections) == set(REPORTS)
    sections['news'] = updated_news(sections['news'])
    publish_reports(sections)
    home = overview()
    page('/','Semiconductor Market Intelligence','Explore U.S.-listed semiconductor stocks, earnings, valuation and SEC filings across the chip supply chain.',
         home, schema={'@type':'WebSite','name':'SiliconScope'},dataset='market_feed.json')
    discovery()
    print(f'Built {len(pages)} pages and {len(stocks)} company records for {DATE}.')


if __name__ == '__main__':
    main()
