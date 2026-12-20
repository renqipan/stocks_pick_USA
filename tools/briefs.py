"""Citable Markdown from the published stock records and static report bodies."""
import re
from html.parser import HTMLParser
from urllib.parse import urljoin


def link(label, url):
    return f'[{label}]({url.replace(" ", "%20").replace("(", "%28").replace(")", "%29")})'


def table(rows):
    if len(rows) < 2:
        return ''
    # Strip control-only columns such as watchlist buttons.
    keep = [i for i in range(len(rows[0])) if any(i < len(r) and r[i] != '' for r in rows[1:])]
    lines = []
    for row in rows:
        cells = [str(row[i]).replace('|', r'\|') if i < len(row) and row[i] is not None else '—' for i in keep]
        lines.append('| ' + ' | '.join(cells) + ' |')
    lines.insert(1, '| ' + ' | '.join(['---'] * len(keep)) + ' |')
    return '\n'.join(lines)


def company(s, site):
    f, q, a = s['financials'], s['quote'], s['annual_estimate']
    review, model = s['review'], s['ten_year']
    cash = f['cash_flow']
    ticker, page = s['ticker'], s['url']
    links = [link('Company JSON', s['json']), link('SEC EDGAR', s['filings_url']),
             link('Sector peers', site + '/sectors/' + s['sector'])]
    lines = [
        f"CIK {s['cik']} · " + ' · '.join(s['exposure']) + ' · ' + ' · '.join(links),
        '## Market observations',
        f"{link('U.S. close', q['source_url'])} on {q['date']} was {s['quote_currency']} {q['last']:,} "
        f"({q['change_percent']:+}% for the session)."
    ]
    if 'weekly_review' in s:
        w, filing = s['weekly_review'], s['latest_filing']
        lines.append(f"{link('Weekly comparison', w['url']+'#week-'+ticker)} · {w['week_start']} to {w['price_date']} "
                     f"{w['week_pct']:+.2f}% ({w['vs_soxx_pp']:+.2f} pp vs SOXX). "
                     f"20-session price return {w['sessions_20_pct']:+.2f}%. "
                     f"Share volume {w['relative_volume']:.2f}× the prior 20-session average.")
        lines.append(f"Latest tracked SEC form as of {filing['checked_at']} · "
                     f"{link(filing['form'],filing['url'])} filed {filing['date']} · {filing['accession']}.")
    if q.get('data_stale'):
        lines.append('The published quote was marked stale at the research cutoff.')
    ratios = [f'{kind} {q[kind + "_pe"]}×' for kind in ('trailing', 'forward') if q[kind + '_pe'] is not None]
    if ratios:
        lines.append(link('P/E', q['valuation_source_url']) + ' · ' + ' · '.join(ratios) +
                     '. Forward multiples use estimated earnings.')
    if s['missing']:
        gaps = [k.replace('_pe', ' P/E').replace('_', ' ') for k in s['missing']]
        lines.append('Unavailable in this review — ' + ', '.join(gaps) + '.')

    fields = ('period', 'revenue_m', 'growth_pct', 'operating_income_m', 'operating_margin_pct', 'net_income_m', 'eps')
    lines += [
        '## ' + link('Reported results', page + '#financials'),
        f"{link('Fiscal quarters', f['quarterly_source'])} · {f['currency']} millions except EPS per share "
        "and percentages. Operating margin is calculated from operating income and revenue.",
        table([['Period', 'Revenue', 'Revenue YoY %', 'Operating income', 'Operating margin %', 'Net income', 'EPS']] +
              [[row[key] for key in fields] for row in f['quarters']]),
    ]
    for row in f['quarters']:
        if row.get('eps_source'):
            lines.append(link(row['period'] + ' EPS', row['eps_source']) + ' · ' + row['eps_note'])
    if ticker == 'TSM':
        lines.append('EPS is in TWD per ordinary share. The U.S. listing trades in USD per ADR. '
                     'Currency translation affects revenue growth comparisons.')
    lines += ['## ' + link('Cash conversion', page + '#cash-flow')]
    lines.append(f"{link('Cash flow', cash['source'])} · {cash['period']} ending {cash['ending']} · "
                 f"{cash['currency']} millions. Operating cash of {cash['operations_m']:,} less gross capex "
                 f"of {cash['capex_m']:,} leaves {cash['cash_after_capex_m']:,} (calculated).")
    for event in s['events']:
        lines.append(link(event['period'] + ' ' + event['type'], event['url']) + ' · ' +
                     link('Dated evidence and SEC accessions', event['json']))

    lines += ['## ' + link('Analyst estimate', page + '#valuation'),
              f"FY{a['fiscal_year']} {link('sales estimate', a['source'])} of {a['currency']} "
              f"{a['sales_m']:,} million observed {a['observed_at']}."]
    if a.get('previous_sales_m') is not None:
        lines.append(f"Previous observation on {a['previous_observation']} was {a['currency']} "
                     f"{a['previous_sales_m']:,} million.")
    if a['note']:
        lines.append(a['note'])

    cited = {q['source_url'], q['valuation_source_url'], a['source']}
    evidence = {}
    if review:
        g, quarter = review['guidance_check'], review['latest_quarter']
        evidence.update(review['sources'])
        unit = {'$': 'USD', '€': 'EUR', 'NT$': 'TWD'}[g['currency']]
        results = evidence.get('Results') or evidence.get('Q4 exhibit')
        period = link(quarter['period'], results) if results else quarter['period']
        cited.add(results)
        lines += ['## Management guidance',
                  f"Following {period} ended {quarter['end']} ({quarter['accounting']}), "
                  f"the next-quarter sales midpoint was {unit} {g['next_quarter_midpoint_m']:,} million.",
                  '## ' + link('Editorial assessment', page + '#conviction'),
                  f"{link('Conviction', site + '/stock-screen#review-' + ticker)} {s['score']}/100 "
                  f"(previously {review['previous_score']}/100) · "
                  + ('Qualifying entry' if review['fresh_entry'] else 'No fresh entry') + '.',
                  review['score_rationale'], g['interpretation'],
                  '**Cash quality · ' + review['cash_flow']['period'] + '.** ' + review['cash_quality'],
                  '**What to check next.** ' + review['upgrade_test'],
                  '**Downside risk.** ' + review['downside_test']]
    if model:
        evidence.update(model['filing_links'])
        lines += ['## ' + link('Ten-year scenario', page + '#scenario'),
                  model['technology_thesis'],
                  f"Under the {link('illustrative 10× model', site + '/long-term-research#comparison')}, "
                  f"a terminal P/E of {model['terminal_pe']}×, a {model['assumed_terminal_net_margin']:.1%} net margin "
                  f"and {model['assumed_terminal_diluted_shares_m']:.2f} million diluted shares require annual "
                  f"sales of USD {model['required_revenue_b']:.2f} billion "
                  f"({model['required_revenue_cagr_percent']:.1f}% compound annual growth). "
                  "This is a hypothetical threshold.",
                  '**Milestones.** ' + ' '.join(model['milestones']),
                  '**Downside risk.** ' + model['failure']]
    if evidence:
        lines += ['## ' + link('Filings and supporting sources', page + '#filings'),
                  '\n'.join('- ' + link(k, v) for k, v in evidence.items() if v not in cited)]
    if s['news']:
        lines += ['## Industry evidence']
        for item in s['news']:
            lines.append(link(item['publisher'] + ' · ' + item['date'], item['url']) + ' · ' +
                         item['access'] + '. ' + item['signal'])
    return '\n\n'.join(lines)


def compact(text):
    return ' '.join(text.split())


class Report(HTMLParser):
    """Render the site's report templates, keeping links and tables without UI controls."""
    void = {'br', 'img', 'input', 'hr', 'source', 'wbr', 'link', 'meta'}
    omit = {'script', 'style', 'svg', 'form', 'button', 'select', 'label', 'nav', 'h1',
            'noscript', 'template', 'dialog', 'textarea'}
    decorative = {'company-logo', 'jump', 'edition', 'review-link', 'model-link', 'prompt-refs'}

    def __init__(self, url):
        super().__init__()
        self.url = url
        self.stack = []
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in self.void:
            if tag == 'br':
                self.parts.append(' ')
            return
        self.stack.append((tag, dict(attrs), self.parts))
        self.parts = []

    def handle_startendtag(self, tag, attrs):
        if tag in self.void:
            self.handle_starttag(tag, attrs)
        else:
            super().handle_startendtag(tag, attrs)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1][0] != tag:
            return
        parts = self.parts
        _, attrs, self.parts = self.stack.pop()
        classes = set(attrs.get('class', '').split())
        if (tag in self.omit or 'hidden' in attrs or attrs.get('aria-hidden') == 'true'
                or attrs.get('role') == 'navigation' or self.decorative & classes):
            return
        if tag in ('thead', 'tbody', 'tfoot', 'tr', 'table'):
            rows = [p for p in parts if isinstance(p, list)]
            if tag == 'tr':
                self.parts.append([cell[0] for cell in rows])
            elif tag == 'table':
                # The historical archive grows with each review. Never split a row or a source link.
                self.parts.append('\n\n' + table(rows[:61]) + '\n\n')
                if len(rows) > 61:
                    self.parts.append('First 60 rows shown. ' + link('Full table', self.url) + '\n\n')
            else:
                self.parts.extend(rows)
            return
        raw = ''.join(parts)
        text = compact(raw)
        if tag in ('th', 'td'):
            self.parts.append([text])
        elif not text:
            return
        elif tag == 'a' and attrs.get('href'):
            target = urljoin(self.url, attrs['href'])
            self.parts.append(' ' + link(text.rstrip(' →↗↑'), target) + ' ')
        elif tag in ('h2', 'h3', 'h4', 'h5', 'h6'):
            self.parts.append('\n\n' + '#' * int(tag[1]) + ' ' + text + '\n\n')
        elif tag == 'pre':
            self.parts.append('\n\n```\n' + raw.strip() + '\n```\n\n')
        elif tag == 'li':
            self.parts.append('\n- ' + text + '\n')
        elif tag == 'summary':
            self.parts.append('\n\n**' + text + '**\n\n')
        elif tag == 'details' and 'stock-review' in classes:
            # Each full review already has its own focused, sourced company brief.
            summary = next((compact(p).strip('*') for p in parts if p.strip().startswith('**')), attrs['id'])
            self.parts.append('\n- ' + link(summary, self.url + '#' + attrs['id']) + '\n')
        elif tag in ('p', 'div', 'section', 'article', 'details', 'header', 'ul', 'ol', 'dl', 'blockquote'):
            self.parts.append('\n\n' + raw.strip() + '\n\n')
        else:
            self.parts.append(' ' + raw + ' ')

    def markdown(self):
        source = ''.join(self.parts)
        blocks = []
        for i, block in enumerate(source.split('```')):
            if i % 2:
                blocks.append(block)
            else:
                clean = '\n'.join(compact(line) for line in block.split('\n'))
                blocks.append(re.sub(r' +([.,)])', r'\1', re.sub(r'\n{3,}', '\n\n', clean)))
        return '```'.join(blocks).strip()


def render(path, title, desc, body, stock, context):
    site = context['site']
    canonical = site + path
    if stock:
        content = company(stock, site)
    else:
        report = Report(canonical)
        report.feed(body)
        report.close()
        content = report.markdown() or desc
    return '\n\n'.join([
        '# ' + title,
        f"{link('SiliconScope', canonical)} · Reviewed {context['as_of']} · Revision {context['revision']}",
        f"Research cutoff {context['research_cutoff']} · U.S. close {context['quote_date']} · "
        + link('Dated market snapshot', context['latest_snapshot']),
        content,
        '## Review notes',
        'Check for later filings and amendments. Cite the reporting period, currency, and original source. '
        'Distinguish reported results from estimates, scenarios, and editorial scores. '
        + link('Methodology', site + '/methodology') + ' · '
        + link('Review a claim', site + '/agents' + ('?ticker='+stock['ticker'] if stock else ''))
        + ' · Educational research only.'
    ]) + '\n'
