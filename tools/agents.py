"""Publish fact-checking tasks and an accessible, shareable review desk."""
from datetime import datetime
from html import escape
from urllib.parse import urlencode

ISSUE = 'https://github.com/renqipan/stocks_pick_USA/issues/new'
TOPICS = {
    'margin': ('Operating margin', 'Recalculate operating income divided by revenue. Compare the inputs with the issuer’s quarterly statement and explain any rounding differences.'),
    'cash': ('Cash flow', 'Subtract gross capital spending from operating cash flow for the same period. Check any difference from the issuer’s definition of free cash flow.'),
    'sales': ('Sales outlook', 'Check the fiscal year, currency and observation date. Separate the analyst estimate from company guidance and actual sales. Flag unavailable historical estimates.'),
}
VERDICT = ('Classify the claim as supported, disputed or lacking evidence. Show your work, cite dated sources '
           'and explain any correction. Identify newer evidence separately.')


def prepare(stocks, context):
    """The first rendered example and every interactive selection share one source."""
    rows = {}
    for ticker, s in stocks.items():
        f = s['financials']
        quarter, cash, forecast = f['quarters'][0], f['cash_flow'], s['annual_estimate']
        margin = quarter['operating_margin_pct']
        # A margin is undefined when revenue is zero.
        display = f'{margin:,.1f}%' if margin is not None else 'unavailable'
        checks = {
            'margin': dict(period=quarter['period'], kind='Calculated', value=display,
                           claim=f"{quarter['period']} operating margin was {display} on {f['currency']} {quarter['operating_income_m']:,} million of operating income and {quarter['revenue_m']:,} million of revenue.",
                           url=s['url']+'#financials', source=f['quarterly_source']),
            'cash': dict(period=f"{cash['period']} ending {cash['ending']}", kind='Calculated',
                         value=f"{cash['currency']} {cash['cash_after_capex_m']:,}M",
                         claim=f"Cash after capex for {cash['period']} ending {cash['ending']} was {cash['currency']} {cash['cash_after_capex_m']:,} million. Operating cash flow was {cash['operations_m']:,} million and capital spending was {cash['capex_m']:,} million.",
                         url=s['url']+'#cash-flow', source=cash['source']),
            'sales': dict(period=f"FY{forecast['fiscal_year']}", kind='Analyst estimate',
                          value=f"{forecast['currency']} {forecast['sales_m']:,}M",
                          claim=f"The FY{forecast['fiscal_year']} analyst sales estimate observed on {forecast['observed_at'][:10]} was {forecast['currency']} {forecast['sales_m']:,} million.",
                          url=s['url']+'#valuation', source=forecast['source']),
        }
        sources = (s['review'] or {}).get('sources') or (s['ten_year'] or {}).get('filing_links', {})
        reports = {label:url for label,url in sources.items()
                   if url.startswith('https://www.sec.gov/Archives/') and
                   (label in ('10-Q', '10-K', '6-K', '20-F') or label.endswith((' 10-K', ' 10-Q')))}
        rows[ticker] = dict(company=s['company'], cik=s['cik'], markdown=s['markdown'],
                            json=s['json'], filings=s['filings_url'], reports=reports, checks=checks)
    cutoff = datetime.fromisoformat(context['research_cutoff'])
    return dict(schema_version='1.0', **context, url=context['site']+'/agents',
                cutoff_label=cutoff.strftime('%B %d, %Y at %H:%M UTC%z'),
                topics={k:dict(label=v[0], instruction=v[1]) for k,v in TOPICS.items()},
                response=VERDICT, feedback=ISSUE+'?template=research-review.yml', companies=rows)


def desk(data, icon):
    base = data['site']
    companies = data['companies']
    symbol = 'MU'
    row = companies[symbol]
    example = row['checks']['margin']
    choices = ''.join(f'<option value="{t}"{" selected" if t==symbol else ""}>{t} · {escape(s["company"])}</option>'
                      for t,s in companies.items())
    controls = ''.join(f'<button type="button" data-topic="{k}" aria-pressed="{str(k=="margin").lower()}">{v[0]}</button>'
                       for k,v in TOPICS.items())
    briefs = ''.join(f'<a href="{s["markdown"][len(base):]}" title="{escape(s["company"])}">{t}</a>' for t,s in companies.items())
    issue = data['feedback']+'&'+urlencode({'title':f'[{symbol}] {example["period"]} operating margin', 'page':example['url']})
    return f'''<section class="review-desk panel" id="review-desk" aria-label="Company review">
    <div class="desk-inputs">
      <h2>Choose a claim</h2>
      <div id="review-controls" hidden>
        <label for="review-company" class="visually-hidden">Company to review</label>
        <div class="desk-select"><select id="review-company">{choices}</select>{icon("ChevronDown")}</div>
        <div class="desk-tabs" role="group" aria-label="Review topic">{controls}</div>
      </div>
      <p id="sample-note">Example for {escape(row["company"])} ({symbol}). See the <a href="/data/v1/reviews.json">full list of claims</a> for all companies.</p>
      <div class="claim" aria-live="polite" aria-atomic="true">
        <span id="review-kind">{example['period']} · {example['kind']}</span>
        <strong id="review-value">{example['value']}</strong>
        <span id="review-label">MU operating margin</span>
      </div>
      <div class="desk-links">
        <a id="review-page" href="{example['url'][len(base):]}">Company page</a>
        <a id="review-brief" href="{row['markdown'][len(base):]}">Markdown</a>
        <a id="review-json" href="{row['json'][len(base):]}">JSON</a>
        <a id="review-source" href="{escape(example['source'])}">Source ↗</a>
        <a id="review-sec" href="{escape(row['filings'])}">EDGAR ↗</a>
      </div>
    </div>
    <div class="desk-output">
      <div class="lib-row"><h2>Review prompt</h2>
        <button class="button primary" data-copy="review-prompt" hidden>{icon('Copy')} Copy prompt</button></div>
      <div id="review-prompt" class="review-text" tabindex="0">
        <p id="review-question">Check this SiliconScope claim for {escape(row['company'])} ({symbol}) as of {data['cutoff_label']}. {escape(example['claim'])}</p>
        <p id="review-method">{escape(TOPICS['margin'][1])}</p>
        <p>{escape(VERDICT)}</p>
        <p class="prompt-refs">The copied prompt includes links to the evidence.</p>
      </div>
      <div class="desk-links"><span id="review-copy-status" role="status"></span>
      <a id="review-feedback" href="{escape(issue)}">Suggest a correction on GitHub {icon("ArrowUpRight")}</a></div>
    </div>
    </section>
    <div class="lib-row subheading"><h2>Connect an agent</h2><a href="/data">Data dictionary →</a></div>
    <div class="agent-access">
      <section class="panel"><h3>Read-only MCP server</h3>
      <p>Use Streamable HTTP. No API key is required.</p>
      <div class="endpoint"><code id="mcp-url">{base}/api/mcp</code>
      <button type="button" data-copy="mcp-url" aria-label="Copy MCP endpoint" class="icon-button" hidden>{icon('Copy')}</button></div>
      <span role="status" id="mcp-copy-status"></span>
      <p>Call <code>search</code> with a query such as “Micron earnings”, then pass a result ID to <code>fetch</code>. Use <code>get_stock</code> for the underlying numbers.</p>
      <p><a href="https://github.com/renqipan/stocks_pick_USA/blob/main/tools/MCP.md">All six tools and examples ↗</a></p></section>
      <section class="panel"><h3>Direct access</h3>
      <p>Read the published files with a single GET request.</p>
      <div class="agent-files">
        <a href="/data/v1/reviews.json"><b>Review questions</b><span>{len(TOPICS)*len(companies)} claims · JSON</span>{icon("ArrowUpRight")}</a>
        <a href="/data/v1/search.json"><b>Research index</b><span>All pages · JSON</span>{icon("ArrowUpRight")}</a>
        <a href="/data/v1/manifest.json"><b>Coverage &amp; dates</b><span>{len(companies)} companies · JSON</span>{icon("ArrowUpRight")}</a>
        <a href="/llms.txt"><b>Reading guide</b><span>Markdown links</span>{icon("ArrowUpRight")}</a>
      </div></section>
    </div>
    <div class="lib-row subheading"><h2>Company briefs</h2><a href="/stocks">Compare companies →</a></div>
    <p>Each Markdown brief links to the underlying evidence. Prices use the {data['quote_date']} U.S. close. Scores reflect editorial judgments.</p>
    <div class="brief-list">{briefs}</div>
    <div class="lib-row subheading"><h2>Review a change</h2><a href="/feed.xml">RSS ↗</a></div>
    <p>Filter the <a href="/data/v1/changes.json">change log</a> by <code>observed_at</code> with its UTC offset. Compare each claim with the relevant source and the <a href="{data['latest_snapshot']}">dated market snapshot</a>. Include the period, units and source URL when <a href="{data['feedback']}">proposing a correction</a>. GitHub issues are public. Check the evidence before posting.</p>
    <script defer src="/agents.js"></script>'''
