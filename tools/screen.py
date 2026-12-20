"""Render the short-term research section from the same records as the per-stock pages."""

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from html import escape


FACTORS = {
    "forward_fundamental_surprise": "Fundamentals",
    "narrative_and_expectation_shift": "Expectations",
    "supply_chain_moat_and_diffusion": "Moat",
    "valuation_and_reaction_gap": "Value",
    "financial_quality_and_positioning_risk": "Quality",
    "evidence_integrity_and_uncertainty": "Evidence",
}


def month_day(iso):
    return date.fromisoformat(iso).strftime("%b %d").replace(" 0", " ")


def money(data, key):
    amount = data[key]
    prefix = data["currency"]
    if abs(amount) >= 1000:
        return f"{prefix}{amount / 1000:,.2f}B"
    return f"{prefix}{amount:,.1f}M"


def pe(number):
    return f'{Decimal(str(number)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)}×'


def link(href, title):
    return f'<a href="{escape(href)}">{escape(title)}</a>'


def change(n, percent=False):
    css = "gain" if n > 0 else "loss" if n < 0 else "steady"
    text = f"{n:+.2f}%" if percent else f"{n:+d}" if n else "0"
    return f'<span class="{css}">{text}</span>'


def table(headers, body, label, css=""):
    columns = "".join(f'<th scope="col">{escape(name)}</th>' for name in headers)
    rows = []
    for attrs, cells in body:
        if len(cells) != len(headers):
            raise ValueError("Column count mismatch in " + label)
        values = []
        for i, (name, cell) in enumerate(zip(headers, cells)):
            style = ' class="candidate"' if not css and not i else ""
            values.append(f'<td{style} data-label="{escape(name)}">{cell}</td>')
        rows.append(f'<tr {attrs}>{"".join(values)}</tr>')
    return (f'<div class="table-wrap{css}"><table aria-label="{escape(label)}"><thead><tr>{columns}'
            f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def candidates(feed, reviews, leaders):
    ranking = feed["rankings"]
    group = ranking["research_priority"]
    if leaders:
        close = month_day(feed["quote_source"]["as_of"])
        headers = [f"Candidate and {close} close", "Investment case and filings",
                   "Valuation and risks", "What would support an entry"]
    else:
        headers = ["Ticker", "Earnings and filings", "Risk and next check"]
    rows = []
    for r in reviews:
        ticker = r["ticker"]
        if (ticker in group) != leaders:
            continue
        q, v, docs = r["latest_quarter"], r["valuation"], r["sources"]
        company = escape(r["company"])
        logo = ""
        if leaders and ticker in {"TSM", "AMAT", "LRCX", "NVDA", "KLAC", "AVGO"}:
            logo = f'<span class="company-logo"><img alt="" height="32" width="32" src="assets/companies/{ticker.lower()}.webp"></span>'
        stock = link("/stocks/" + ticker.lower(), ticker)
        price = link(docs["Price history"], f"${v['reference_close']:,.2f}")
        identity = (f'<div class="identity">{logo}<span><strong>{stock}</strong><small>{company}</small></span></div>'
                    f'<span class="rating">{price} · {r["score"]}/100</span>'
                    f'<a class="review-link" href="#review-{ticker}" aria-label="Read the {ticker} review">Read review</a>')
        filings = " · ".join(link(url, label) for label, url in docs.items() if label in {
            "Results", "10-Q", "10-K", "6-K", "20-F", "Q4 exhibit", "August 10-Q", "FY26 10-K",
            "November sales", "Texas 6-K", "TSMC Texas", "Lease 8-K",
        })
        growth = q["sales_growth_yoy_percent"]
        investment = (f'{escape(q["period"])} sales of {money(q, "revenue_m")} were {abs(growth):g}% '
                      f'{"higher" if growth >= 0 else "lower"} than a year earlier. Operating margin was '
                      f'{q["operating_margin_percent"]:g}%. ')
        risk = link(docs["Quote"], pe(v["forward_pe"]) + " forward earnings")
        risk += f' and {pe(v["trailing_pe"])} trailing earnings. ' + escape(feed["filing_screen"][ticker]["risk"])
        if leaders:
            investment += escape(r["score_rationale"])
            target = feed["valuation_checks"][ticker]["sensitivity"]["price_at_16x"]
            check = f'The 16× review level is ${target:,.2f}. ' + escape(ranking["execution_conditions"][ticker])
            cells = [identity, investment + "<br>" + filings, risk, check]
        else:
            cells = [identity, investment + "<br>" + filings, risk + " " + escape(r["upgrade_test"])]
        rows.append((f'id="stock-{ticker}"', cells))
    return table(headers, rows, "Highest-ranked stocks" if leaders else "Stocks to approach with caution")


def scorecard(feed, reviews):
    model = feed["strict_scoring"]
    threshold = model["fresh_buy_threshold"]
    changes = model["score_changes_since_prior_review"]
    previous = changes["prior_date"]
    cutoff = datetime.fromisoformat(model["review_cutoff"])
    close = month_day(feed["quote_source"]["as_of"])
    passed = sum(r["score"] >= threshold for r in reviews)
    moved = sorted((r for r in reviews if r["change"]), key=lambda r: -r["change"])
    moves = "".join(f'<a href="#review-{r["ticker"]}">{r["ticker"]} {change(r["change"])}</a>' for r in moved)
    evidence = {r["ticker"] for r in reviews if any(r["factor_changes"].values())}
    # The prior filing review revised two AVGO factors in opposite directions.
    offset = previous == "2026-12-17" and "AVGO" in model["reviews"]
    if offset:
        evidence.add("AVGO")
    lookback = (f'Factor changes include the {month_day(feed["as_of"])} adjustments and '
                f'<a href="#review-AVGO">AVGO’s offsetting {month_day(previous)} revisions</a> '
                '(evidence +1, quality −1).') if offset else "The factor filter includes offsetting changes."
    basis = model["review_basis"]
    factors = [f'{title} /{model["weights"][key]}' for key, title in FACTORS.items()]
    comparisons = {
        "score": ("Scores", [*factors, "Change", "Total /100"],
                  "Lower forward P/E breaks ties. Higher quality scores reflect stronger finances and lower company risk."),
        "earnings": ("Earnings", ["Quarter", "Sales", "Sales YoY", "Op. margin", "Next sales guide", "Implied QoQ"],
                     "The midpoint of management’s next-quarter sales range is compared with the latest reported quarter. ASML reports in euros. Other sales and guidance figures use US dollars."),
        "cash": ("Cash flow", ["Period", "Operating cash", "Capex", "After capex", "Net profit", "Cash / profit"],
                 "The last column divides operating cash after capital spending by consolidated net income. Periods vary. See each review for exceptions."),
        "valuation": ("Valuation", [close + " close", "Trailing P/E", "Forward P/E", "P/E if EPS −20%", "Prior close", "Daily move"],
                      f"USD prices at the {close} regular close. The stress test cuts forward earnings by 20% at a fixed price. The daily move compares consecutive closes."),
    }
    views = {key: [] for key in comparisons}
    for r in reviews:
        t = r["ticker"]
        audit = model["focused_score_audit"][t]
        if sum(audit[key] for key in FACTORS) != r["score"] or r["change"] != changes[t]:
            raise ValueError("Score audit failed for " + t)
        q, guide, cash = r["latest_quarter"], r["guidance_check"], r["cash_flow"]
        v, quote = r["valuation"], feed["quotes"][t]
        if v["reference_date"] != feed["quote_source"]["as_of"] or v["reference_close"] != quote["last"]:
            raise ValueError("Quote date or value mismatch for " + t)
        cells = {
            "score": [*(str(audit[k]) for k in FACTORS), change(r["change"]), f'<strong>{r["score"]}</strong>'],
            "earnings": [escape(q["period"]), money(q, "revenue_m"), f'{q["sales_growth_yoy_percent"]:+.1f}%',
                         f'{q["operating_margin_percent"]:.1f}%', money(guide, "next_quarter_midpoint_m"),
                         f'{guide["change_vs_quarter_percent"]:+.1f}%'],
            "cash": [escape(cash["period"]), money(cash, "operating_cash_m"), money(cash, "capital_spending_m"),
                     money(cash, "cash_after_capex_m"), money(cash, "net_income_m"), f'{cash["after_capex_to_profit_percent"]:.1f}%'],
            "valuation": [f'${v["reference_close"]:,.2f}', pe(v["trailing_pe"]), pe(v["forward_pe"]),
                          pe(v["pe_at_20pct_estimate_cut"]), f'${quote["previous_close"]:,.2f}', change(quote["change_percent"], True)],
        }
        attrs = (f'data-symbol="{t}" data-score="{r["score"]}" data-change="{r["change"]}" '
                 f'data-evidence="{"yes" if t in evidence else "no"}"')
        for key, values in cells.items():
            views[key].append((attrs, [f'<a href="#review-{t}" aria-label="{t} company review">{t}</a>', *values]))
    tables, buttons = [], []
    for key, (label, headings, description) in comparisons.items():
        pressed = "true" if key == "score" else "false"
        buttons.append(f'<button aria-controls="compare-{key}" aria-pressed="{pressed}" type="button">{label}</button>')
        grid = table(["Ticker", *headings], views[key], label + " in order of conviction", " scores")
        tables.append(f'<div class="score-view" id="compare-{key}"><p class="score-note">{description} '
                      f'<a href="#reviews">Select a ticker for its review.</a></p>{grid}</div>')
    entry = escape(model["position_sizing_overlay"]["initial_size"])
    return f"""<h3 id="scores">Conviction scores</h3>
<div class="score-intro"><p><strong>{passed} of {len(reviews)} stocks meet the {threshold}-point threshold.</strong> {entry}
<a href="/rankings">Full rankings</a></p><p class="score-stamp">{cutoff:%b %d, %Y · %H:%M} {escape(feed["timezone"])}</p></div>
<div class="score-moves"><span>Score changes since {month_day(previous)}</span>{moves}</div>
<div class="score-tools" hidden><div aria-label="Choose comparison" class="view-switch" role="group">{"".join(buttons)}</div>
<select aria-label="Filter comparison" id="score-filter"><option value="all">All {len(reviews)} stocks</option>
<option value="high">Score of {threshold}+ ({passed})</option><option value="moved">Changed scores ({len(moved)})</option>
<option value="evidence">Evidence or factor changed ({len(evidence)})</option></select></div>
<p class="score-note">{lookback}</p>
{"".join(tables)}
<p class="score-status" role="status" aria-live="polite"></p>
<details class="score-method panel"><summary>How the scores and entry rules work</summary>
<p>{escape(basis["limitations"])} The score ranks investment cases. It cannot predict a probability of success.</p>
<p><strong>Fundamentals</strong> cover earnings and guidance. <strong>Expectations</strong> compare demand trends with market assumptions. <strong>Moat</strong> measures competitive advantage in the supply chain. <strong>Value</strong> compares price with earnings and potential downside. <strong>Quality</strong> covers cash flow, concentration, financing and dilution. <strong>Evidence</strong> reflects how complete and reliable the disclosures are.</p>
<p>A fresh entry requires at least {threshold} points, current filings, sound controls and no unresolved liquidity issue. After a selloff we require three closes without a new low and continued stability, then recheck valuation, guidance and customer financing. This rule has not been backtested. <a href="/history">Review history</a> · <a href="/market_feed.json">Research feed</a></p></details>"""


def review(r):
    t = r["ticker"]
    q, cash = r["latest_quarter"], r["cash_flow"]
    v, guide = r["valuation"], r["guidance_check"]
    movement = change(r["change"]) if r["change"] else ""
    score = (f'{r["previous_score"]} → {r["score"]} points' if movement else f'Unchanged at {r["score"]} points')
    factors = ", ".join(f"{FACTORS[k]} {n:+d}" for k, n in r["factor_changes"].items() if n)
    if factors:
        score += " · " + factors
    sources = " · ".join(link(url, title) for title, url in r["sources"].items())
    stats = {
        escape(q["period"]) + " sales": f'{money(q, "revenue_m")} · {q["sales_growth_yoy_percent"]:+.1f}% YoY',
        "Operating margin": f'{q["operating_margin_percent"]:.1f}%',
        "Next sales guide": money(guide, "next_quarter_midpoint_m"),
        "Forward P/E": pe(v["forward_pe"]),
    }
    figures = "".join(f"<div><dt>{term}</dt><dd>{value}</dd></div>" for term, value in stats.items())
    return f"""<details class="stock-review panel" id="review-{t}">
<summary><strong>{t}</strong><span class="review-title">{escape(r["headline"])}</span><span class="review-total">{r["score"]} {movement}</span><svg aria-hidden="true" class="icon"><use href="#i-ChevronDown"></use></svg></summary>
<div class="review-body">
<div class="review-info"><strong>{escape(r["company"])}</strong> · {score}</div>
<dl class="review-stats">{figures}</dl>
<div class="review-grid">
<div><h4>Why this score</h4><p>{escape(r["score_rationale"])}</p>
<p><a href="/stocks/{t.lower()}">{t} company research</a> · <a href="/rankings">Compare rankings</a></p></div>
<div><h4>What the estimate requires</h4><p>{escape(guide["interpretation"])}</p>
<p class="review-fine">Quarter ended {q["end"]} · {escape(q["accounting"])}. The {month_day(v["reference_date"])} close was ${v["reference_close"]:,.2f}. A 20% earnings cut raises forward P/E to {pe(v["pe_at_20pct_estimate_cut"])} at that price.</p></div>
<div><h4>Cash flow and earnings</h4><p>{escape(r["cash_quality"])}</p>
<p class="review-fine">{escape(cash["period"])} cash after capex was {money(cash, "cash_after_capex_m")}, or {cash["after_capex_to_profit_percent"]:.1f}% of profit. {escape(cash["comparability_note"])}</p></div>
<div><h4>What to watch</h4><p>{escape(r["upgrade_test"])}</p>
<p><strong>Downside risk.</strong> {escape(r["downside_test"])}</p></div>
</div>
<div class="review-sources"><p>{sources}</p><a href="#scores">Back to scores ↑</a></div>
</div></details>"""


def render(feed: dict) -> str:
    ranking, model = feed["rankings"], feed["strict_scoring"]
    reviews = sorted(model["reviews"].values(), key=lambda r: (-r["score"], r["valuation"]["forward_pe"]))
    if set(model["reviews"]) != set(model["candidate_scores"]):
        raise ValueError("Every scored candidate must have a review")
    risk = feed["market_emotion"]
    sox = feed["quote_source"]["stabilization"]
    entries = len(ranking["actionable_buys"])
    long_term = ranking["longer_term_picks"]
    long_checks = []
    for ticker in long_term:
        limit = ranking["longer_term_actions"][ticker]["consider_up_to_usd"]
        last = feed["quotes"][ticker]["last"]
        long_checks.append(f"{ticker} closed at ${last:,.2f}. Reassess at ${limit:,.2f} or lower if earnings estimates hold.")
    cards = [
        ("Qualifying entries", f'{entries} stock{"s" if entries != 1 else ""}', ranking["positioning"]),
        ("Longer-term research", ", ".join(long_term) or "None", " ".join(long_checks)),
        ("Market risk", f'{risk["score"]} / 100', risk["basis"]),
    ]
    metrics = "".join(f'<article class="card"><p class="kicker">{name}</p><div class="metric-big">{escape(result)}</div>'
                      f'<p class="metric-caption">{escape(text)}</p></article>' for name, result, text in cards)
    day = feed["as_of"]
    week = feed['weekly_review']
    weekly_link = escape(week['url'])
    return f"""<section id="today" class="page shell report" data-label="Stock screen">
<header class="page-head"><div class="edition"><span><i></i>Short-term research</span><time datetime="{day}">Reviewed {day}</time></div>
<h2>Stock screen</h2><p>{escape(ranking["actionable_status"])}</p></header>
<div class="cards-3">{metrics}</div>
<p class="thesis">The <a href="{weekly_link}">weekly market review</a> covers price moves, share volume and recent filings. The thresholds below use the {month_day(week["price_date"])} close.</p>
<div class="jump" role="navigation" aria-label="Report sections"><a href="#leaders">Leaders</a><a href="#caution">Caution</a><a href="#scores">Scorecard</a><a href="#reviews">Reviews</a></div>
<h3 id="leaders">Highest-ranked stocks</h3>
{candidates(feed, reviews, True)}
<p class="thesis"><strong>Short-term entry rule.</strong> The SOX closed above its {month_day(sox["reference_date"])} low of {sox["reference_low"]:,.2f} for {sox["sessions_without_new_closing_low"]} sessions. The minimum is {sox["required_sessions"]} sessions. Valuation, guidance and customer financing still need to pass separate checks. {link(sox["source_url"], "SOX history")}</p>
<p class="thesis"><strong>Two- to three-year view.</strong> {escape(ranking["valuation_policy"])}</p>
<p class="thesis"><strong>Downside scenario.</strong> {escape(ranking["downside_scenario"])} Forward earnings estimates can cover different fiscal periods. TSMC uses US dollars per ADR.</p>
<h3 id="caution">Stocks to approach with caution</h3>
{candidates(feed, reviews, False)}
{scorecard(feed, reviews)}
<h3 id="reviews">Company reviews</h3>
<p class="review-intro">Compare management’s next-quarter guidance with the annual sales estimate from Stock Analysis. We subtract reported sales and the guidance midpoint to calculate the average sales required in later quarters. For a final quarter, we compare the implied sales directly with guidance.</p>
{"".join(review(r) for r in reviews)}
</section>"""
