"""Build /history and the v1 archive. See research/history/README.md for refresh steps."""

import calendar
import csv
import json
import subprocess
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date, timedelta
from html import escape
from pathlib import Path

GITHUB = "https://github.com/renqipan/stocks_pick_USA/blob/"
CSV = "best_buy_watchlist_history.csv"
WINDOWS = ("1w", "1m", "3m", "6m", "12m")
BENCHMARKS = ("SOXX", "SPY")
LISTS = {
    "Best Buy Watchlist Today": "Buy watchlist",
    "Short-Term Research Priorities": "Short term",
    "Two- to Three-Year Investment Picks": "2–3 years",
    "2–3 Year Picks": "2–3 years",
    "Long-term 10x Research": "10× research",
}


def snapshot(feed, revision=None):
    model = feed.get("strict_scoring", {})
    ranks = feed["rankings"]
    candidates = model.get("candidate_scores", {})
    return {
        "as_of": feed["as_of"],
        "research_cutoff": feed.get("research_cutoff"),
        "revision": revision,
        "source": GITHUB + revision + "/market_feed.json" if revision else "/market_feed.json",
        "methodology_version": model.get("methodology_version"),
        "fresh_buy_threshold": model.get("fresh_buy_threshold"),
        "risk_score": feed.get("market_emotion", {}).get("score"),
        "highest_confidence_buys": ranks["highest_confidence_buys"],
        "actionable_buys": ranks.get("actionable_buys"),
        "research_priority": ranks.get("research_priority"),
        "scores": {s: row["score"] for s, row in candidates.items()},
        "decisions": {s: row.get("decision") for s, row in candidates.items()},
    }


def extract_revisions(root: Path, ref: str):
    """Manual refresh only. Normal site builds work in shallow clones and without Git."""
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True)

    commits = git("rev-list", "--reverse", ref, "--", "market_feed.json").splitlines()
    records = [snapshot(json.loads(git("show", sha + ":market_feed.json")), sha) for sha in commits]
    path = root / "research/history/reviews.json"
    path.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":"))
                                      for r in records) + "\n]\n", encoding="utf-8")


def target_date(start, window):
    anchor = date.fromisoformat(start)
    if window == "1w":
        return (anchor + timedelta(days=7)).isoformat()
    year_delta, month = divmod(anchor.month - 1 + int(window[:-1]), 12)
    year = anchor.year + year_delta
    day = min(anchor.day, calendar.monthrange(year, month + 1)[1])
    return date(year, month + 1, day).isoformat()


def observe(review, ticker, prices):
    """Use a shared US calendar. Never slide a missing stock observation to a later session."""
    sessions = prices["sessions"]
    pos = bisect_right(sessions, review)
    start = sessions[pos] if pos < len(sessions) else None
    if review < prices["first_snapshot_date"]:
        return None, {w: {"status": "outside_coverage"} for w in WINDOWS}
    bars = prices["closes"]
    results = {}
    for window in WINDOWS:
        result = results[window] = {"status": "pending"}
        if not start:
            continue
        target = result["target_date"] = target_date(start, window)
        end_pos = bisect_left(sessions, target)
        if end_pos >= len(sessions):
            continue
        end = result["end_date"] = sessions[end_pos]
        symbols = (ticker, *BENCHMARKS)
        if not all(bars.get(s, {}).get(d, 0) > 0 for s in symbols for d in (start, end)):
            result["status"] = "missing_prices"
            continue
        ret, soxx, spy = (100 * (bars[s][end] / bars[s][start] - 1) for s in symbols)
        result.update(status="complete", return_pct=round(ret, 4),
                      soxx_pct=round(soxx, 4), spy_pct=round(spy, 4),
                      excess_soxx_pp=round(ret - soxx, 4), excess_spy_pp=round(ret - spy, 4))
    return start, results


def build_archive(root: Path, feed: dict):
    inputs = root / "research/history"
    records = json.loads((inputs / "reviews.json").read_text(encoding="utf-8"))
    prices = json.loads((inputs / "reference_closes.json").read_text(encoding="utf-8"))
    if prices["sessions"] != sorted(set(prices["sessions"])) or prices["sessions"][-1] != prices["as_of"]:
        raise ValueError("Expected a complete, ordered US session calendar")
    if max(prices["as_of"], records[-1]["as_of"]) > feed["as_of"]:
        raise ValueError("History exceeds the review date")
    latest = snapshot(feed)
    if snapshot(feed, records[-1]["revision"]) != records[-1]:
        records.append(latest)
    final = {r["as_of"]: r for r in records}
    for r in records:
        r["last_on_date"] = final[r["as_of"]] is r
    observations = []
    with (root / CSV).open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            day, ticker = row["snapshot_date"], row["ticker"]
            if day > feed["as_of"]:
                raise ValueError("Watchlist exceeds the review date")
            row["list"] = LISTS.get(row["watchlist_name"], row["watchlist_name"])
            row["archived_quote"] = float(row.pop("close") or 0) or None
            row["skipped"] = ticker == "NONE"
            if not row["skipped"]:
                row["start_date"], row["windows"] = observe(day, ticker, prices)
            observations.append(row)
    return {
        "schema_version": "1.0", "as_of": feed["as_of"],
        "safe_harbor": feed.get("safe_harbor", "Educational information only. Not financial advice."),
        "timezone": feed["timezone"], "price_cutoff": prices["as_of"],
        "method": {
            "source": "/" + CSV,
            "scope": "Each named CSV row is one research observation. NONE records a skipped buy list. The same company can recur across dates or lists. No trades are inferred.",
            "start": "First US trading close strictly after the calendar date on the watchlist.",
            "end": "First US close on or after the start plus seven days or the specified calendar months, clamped to month end.",
            "windows": list(WINDOWS),
            "returns": "100 × (end close / start close − 1). Split-adjusted USD prices exclude dividends, costs and taxes. Archived quotes are unadjusted records and unused.",
            "excess": "Stock price return less benchmark return in percentage points over identical dates, before rounding.",
            "missing": "Pending periods and missing closes are excluded. Null actionable_buys means the field was absent. An empty list means no actionable buys.",
            "revisions": "All versions, oldest first. last_on_date identifies the final version used in the daily table. Scoring methods changed over time.",
        },
        "reviews": records, "observations": observations, "prices": prices,
    }


def freeze_prices(root: Path, daily: dict):
    """Manual import of complete, split-adjusted daily series. Keep only comparison prices."""
    sessions = sorted(daily["SPY"])
    if sorted(daily["SOXX"]) != sessions:
        raise ValueError("Reconcile benchmark session calendars before importing prices")
    prices = {
        "as_of": sessions[-1], "first_snapshot_date": (date.fromisoformat(sessions[0]) - timedelta(days=1)).isoformat(),
        "currency": "USD", "field": "Yahoo Finance Close (split-adjusted, excluding dividends)",
        "sources": {s: "https://finance.yahoo.com/quote/" + s + "/history/" for s in sorted(daily)},
        "splits": {
            "KLAC": {"ratio": "10:1", "date": "2026-06-12", "source": "https://www.sec.gov/Archives/edgar/data/319201/000119312526212093/d116682d8k.htm"},
            "SOXX": {"ratio": "3:1", "date": "2026-11-05", "source": "https://www.ishares.com/us/literature/sai/sai-ishares-trust-3-31.pdf#page=3"},
        },
        "sessions": sessions, "closes": daily,
    }
    needed = defaultdict(set)
    with (root / CSV).open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            ticker = row["ticker"]
            if ticker == "NONE":
                continue
            start, windows = observe(row["snapshot_date"], ticker, prices)
            if start:
                for symbol in (ticker, *BENCHMARKS):
                    needed[symbol].add(start)
                    needed[symbol].update(w["end_date"] for w in windows.values() if "end_date" in w)
    prices["closes"] = {
        s: {day: daily[s][day] for day in sorted(needed[s] | {sessions[-1]}) if day in daily[s]}
        for s in sorted(daily)
    }
    path = root / "research/history/reference_closes.json"
    path.write_text(json.dumps(prices, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def attr(value):
    return escape(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def controls(prefix, options):
    controls_html = ""
    for name, label, entries in options:
        choices = "".join(f'<option value="{escape(k)}">{escape(v)}</option>' for k, v in entries)
        controls_html += f'<label>{label}<select id="{prefix}-{name}">{choices}</select></label>'
    return '<div class="hist-filters" hidden>' + controls_html + '</div>'


def comparison_row(row, prices):
    symbol, start = row["ticker"], row["start_date"]
    bars = prices["closes"].get(symbol, {})
    values = {}
    for w, result in row["windows"].items():
        if result["status"] != "complete":
            values[w] = result["status"]
            continue
        end = result["end_date"]
        values[w] = {
            "period": f"{start} → {end}",
            "quotes": f"${bars[start]:,.2f} → ${bars[end]:,.2f}",
            "stock": result["return_pct"],
            "soxx": result["soxx_pct"], "spy": result["spy_pct"],
            "vsSOXX": result["excess_soxx_pp"], "vsSPY": result["excess_spy_pp"],
        }
    first = values["1w"]
    initial = isinstance(first, dict)
    if not initial:
        first = {}

    def move(key, suffix="%"):
        number = first.get(key)
        return f"{number:+.2f}{suffix}" if number is not None else ""

    source = prices["sources"].get(symbol)
    symbol_html = f'<a href="{escape(source)}">{escape(symbol)}</a>' if source else escape(symbol)
    group = escape(row["list"])
    day = row["snapshot_date"]
    return f"""<tr data-day="{day}" data-symbol="{escape(symbol)}" data-group="{group}" data-periods="{attr(values)}"{'' if initial else ' hidden'}>
<td>{symbol_html}<small>{group}</small></td>
<td data-label="Review and window">{day}<small>{first.get('period', '')}</small></td>
<td data-label="Stock"><strong>{move('stock')}</strong><small>{first.get('quotes', '')}</small></td>
<td data-label="SOXX"><span>{move('soxx')}</span><small>{move('vsSOXX', ' pp')}</small></td>
<td data-label="SPY"><span>{move('spy')}</span><small>{move('vsSPY', ' pp')}</small></td>
</tr>"""


def review_row(day, versions):
    final = versions[-1]
    scores = final["scores"]
    top = max(scores.values(), default=None)
    leader = " · ".join(s for s, n in scores.items() if n == top)
    rank = escape(f"{leader}  {top}") if scores else "Unscored"
    buys = final["highest_confidence_buys"]
    label = escape(", ".join(buys)) if buys else "No fresh buys"
    if buys and final["actionable_buys"] == []:
        label += "<small>Conditional only</small>"
    if scores:
        details = " · ".join(escape(f"{s} {n}") for s, n in sorted(scores.items(), key=lambda v: -v[1]))
        rank = f'<details><summary>{rank}</summary><small>{details}</small></details>'
    else:
        rank = f'<span>{rank}</span>'
    links = []
    for i, version in enumerate(versions, 1):
        text = f"v{i}" if len(versions) > 1 else "Feed"
        links.append(f'<a href="{escape(version["source"])}" aria-label="{day} review version {i}">{text}</a>')
    risk = final["risk_score"] if final["risk_score"] is not None else "—"
    return f"""<tr data-day="{day}" data-status="{'listed' if buys else 'empty'}" data-scores="{attr(scores)}">
<td>{day}</td>
<td data-label="Buy watchlist">{label}</td>
<td data-label="Conviction">{rank}</td>
<td data-label="Risk">{risk}</td>
<td data-label="Versions">{' · '.join(links)}</td></tr>"""


def generate(root: Path, feed: dict) -> str:
    archive = build_archive(root, feed)
    path = root / "data/v1/history.json"
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(archive, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    prices = archive["prices"]
    observations = sorted((r for r in archive["observations"] if not r["skipped"]),
                          key=lambda r: r["snapshot_date"], reverse=True)
    daily = defaultdict(list)
    for record in archive["reviews"]:
        daily[record["as_of"]].append(record)
    skipped = sum(not group[-1]["highest_confidence_buys"] for group in daily.values())
    names = sorted({r["ticker"] for r in observations})
    lists = dict.fromkeys(r["list"] for r in observations)
    scored = sorted({s for group in daily.values() for s in group[-1]["scores"]})
    recent = [("new", "Newest first"), ("old", "Oldest first")]
    perf_filters = controls("perf", [
        ("window", "Horizon", [(w, "1 week" if w == "1w" else w[:-1] + (" month" if w == "1m" else " months")) for w in WINDOWS]),
        ("ticker", "Stock", [("", "All stocks")] + [(s, s) for s in names]),
        ("list", "Watchlist", [("", "All lists")] + [(g, g) for g in lists]),
        ("sort", "Sort by", recent + [("stock", "Best return"), ("worst", "Worst return"), ("vsSOXX", "Best vs. SOXX"), ("vsSPY", "Best vs. SPY")]),
    ])
    review_filters = controls("rev", [
        ("ticker", "Conviction", [("", "Top score")] + [(s, s) for s in scored]),
        ("list", "Buy watchlist", [("", "All reviews"), ("empty", "No fresh buys"), ("listed", "Stocks listed")]),
        ("sort", "Sort by", recent + [("highest", "Highest score")]),
    ])
    performance = "".join(comparison_row(row, prices) for row in observations)
    reviews = "".join(review_row(day, daily[day]) for day in sorted(daily, reverse=True))
    sources = prices["sources"]
    splits = prices["splits"]
    withdrawn = next((r["source"] for r in archive["reviews"] if (r["revision"] or "").startswith("c76bb96")), None)
    note = (f'The <a href="{withdrawn}">November 23 two-to-three-year list</a> remains in the log even though a later revision that day removed it.' if withdrawn else "")
    return f"""{STYLE}
<div id="decision-history">
<p class="hist-links"><a href="#comparisons">Return comparisons</a><a href="#decisions">Review archive</a><a href="/data/v1/history.json">History JSON</a></p>
<section id="comparisons" aria-labelledby="hist-return-title">
<h2 id="hist-return-title">Watchlist returns</h2>
<p>How did each stock move after its review? Compare split-adjusted price changes through {prices['as_of']} with the semiconductor sector and the S&amp;P 500. These are reference returns. No trades are assumed.</p>
{perf_filters}
<div class="hist-stats panel" hidden aria-live="polite">
<div>Complete windows<strong id="perf-n"></strong></div>
<div>Beat SOXX<strong id="perf-soxx"></strong></div>
<div>Beat SPY<strong id="perf-spy"></strong></div>
</div>
<noscript><p>Showing all completed one-week comparisons. Other horizons are available in the history JSON.</p></noscript>
<p id="perf-caption" class="hist-caption" role="status"></p>
<div class="table-wrap"><table aria-label="Watchlist returns and differences from benchmarks">
<thead><tr><th>Stock / list</th><th>Review / window</th><th>Stock / USD closes</th><th>SOXX / stock lead</th><th>SPY / stock lead</th></tr></thead>
<tbody>{performance}</tbody></table></div>
<button type="button" class="hist-more" hidden></button>
<details class="hist-method panel"><summary>How to read the comparisons</summary>
<p>Each stock starts at the first US close strictly after its watchlist date. A week is seven calendar days. Month periods use the same date in the target month or its last day. If markets are closed, we use the next session. The stock and both funds must have prices on the same two dates.</p>
<p>The number below each fund is the stock’s return minus the fund’s return in percentage points (pp). A positive difference means the stock did better, even when both fell. We exclude dividends, fees and taxes.</p>
<p>Each named row in the <a href="/{CSV}">watchlist log</a> counts once, including repeat appearances and conditional ideas. Windows can overlap. Counts describe those rows and cannot be read as portfolio performance. We exclude no-buy rows, incomplete windows and dates without a log entry. {note}</p>
<p>Stock links open Yahoo Finance price histories. We use the Close column for each stock, <a href="{sources['SOXX']}">SOXX</a> and <a href="{sources['SPY']}">SPY</a>. This accounts for the <a href="{splits['KLAC']['source']}">KLA 10-for-1 split</a> and <a href="{splits['SOXX']['source']}">SOXX 3-for-1 split</a>. Original log quotes are kept separately.</p>
</details>
</section>
<section id="decisions" aria-labelledby="hist-review-title">
<h2 id="hist-review-title">Review archive</h2>
<p>Across {len(daily)} review dates, {skipped} ended with no fresh buys. Each row shows the day’s last review. Select a stock to follow its score or expand a score to see the full ranking. Version links run from earliest to latest.</p>
{review_filters}
<p id="rev-caption" class="hist-caption" role="status"></p>
<div class="table-wrap"><table aria-label="Daily reviews and conviction scores">
<thead><tr><th>Review date</th><th>Buy watchlist</th><th>Conviction</th><th>Risk / 100</th><th>Versions</th></tr></thead>
<tbody>{reviews}</tbody></table></div>
<button type="button" class="hist-more" hidden></button>
<p class="hist-caption">Higher risk scores indicate more market risk. The scoring model changed over time. Unscored reviews predate the model. A listing can carry conditions and does not establish that an entry signal fired.</p>
</section>
</div>{SCRIPT}"""


STYLE = """<style>
#decision-history { margin-bottom: 38px; font-variant-numeric: tabular-nums; }
#decision-history section { margin-top: 32px; }
#decision-history h2 { margin-bottom: 12px; }
#decision-history p { max-width: 870px; }
#decision-history .hist-links { display: flex; flex-wrap: wrap; gap: 8px 22px; font-size: 14px; }
#decision-history .hist-filters { display: flex; gap: 12px; flex-wrap: wrap; margin: 18px 0; }
#decision-history label { flex: 1 1 140px; min-width: 0; color: var(--mute); font-size: 12px; }
#decision-history select, #decision-history button {
  display: block; margin: 4px 0 0; padding: 10px 12px; color: var(--ink); background: var(--panel);
  font: 500 14px/1.4 Inter, sans-serif; border: 1px solid var(--line); border-radius: 9px; cursor: pointer;
}
#decision-history select { width: 100%; min-height: 42px; }
#decision-history button { margin: 12px auto 18px; }
#decision-history :is(button,select):hover { border-color: var(--accent); }
#decision-history .hist-stats { display: grid; grid-template-columns: repeat(3,1fr); padding: 20px 0; }
#decision-history .hist-stats div { color: var(--body); font-size: 13px; padding: 0 22px; }
#decision-history .hist-stats div + div { border-left: 1px solid var(--line); }
#decision-history .hist-stats strong { display: block; margin-top: 5px; color: var(--ink); font-size: clamp(20px, 2vw, 27px); line-height: 1.2; letter-spacing: -.04em; }
#decision-history .hist-caption, #decision-history td small { color: var(--mute); font-size: 13px; }
#decision-history .hist-caption { margin: 16px 0 0; }
#decision-history td small { display: block; margin-top: 3px; font-weight: 430; }
#decision-history td a { font-weight: 600; }
#decision-history .hist-positive { color: var(--green); }
#decision-history .hist-negative { color: var(--red); }
#decision-history .hist-method { padding: 17px 20px; margin-top: 18px; }
#decision-history .hist-method p { margin-top: 10px; font-size: 14px; }
#decision-history summary { color: var(--ink); font-weight: 550; }
#decision-history summary:hover { color: var(--accent); }
@media (min-width:821px) {
  #decision-history :is(th,td) { padding: 14px clamp(10px,1.6vw,20px); }
  #decision-history #comparisons :is(th,td):nth-child(n+3) { text-align: right; }
  #decision-history #decisions td:nth-child(3) { width: 27%; }
  #decision-history #decisions td:nth-child(4) { width: 12%; }
}
@media (max-width:820px) {
  #decision-history .table-wrap { border: 0; background: none; border-radius: 0; }
  #decision-history tr { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 14px 10px; }
  #decision-history tr td { padding: 0; margin: 0; border: 0; }
  #decision-history tr td:first-child { grid-column: 1/-1; display: flex; align-items: baseline; gap: 10px; }
  #decision-history #comparisons tr td:nth-child(-n+3) { grid-column: 1/-1; }
  #decision-history #comparisons tr td:nth-child(-n+3) small { display: inline; margin-left: 8px; }
  #decision-history tr td small { font-size: 12px; }
  #decision-history .hist-stats div { padding: 0 10px; font-size: 12px; }
  #decision-history .hist-stats { padding: 14px 0; }
}
@media (max-width:660px) {
  #decision-history .hist-filters { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); }
  #decision-history .hist-stats { align-items: end; }
  #decision-history select { padding-inline: 7px; font-size: 13px; }
  #decision-history #comparisons tr td:first-child { justify-content: space-between; }
  #decision-history #comparisons tr td:nth-child(2) small { display: block; margin-left: 0; }
}
@media (max-width:380px) {
  #decision-history #comparisons tr td:nth-child(3) small { display: block; margin-left: 0; }
  #decision-history .hist-stats div { padding-inline: 7px; }
}
</style>"""


SCRIPT = """<script>
(() => {
  const byId = id => document.getElementById(id);
  const value = id => byId(id).value;
  const count = (n, noun) => n + ' ' + noun + (n === 1 ? '' : 's');
  const signed = n => (n >= 0 ? '+' : '') + n.toFixed(2);
  function color(node, n, suffix) {
    node.textContent = signed(n) + suffix;
    node.className = n > 0 ? 'hist-positive' : n < 0 ? 'hist-negative' : '';
  }
  function updateReturn(row, data) {
    const cells = row.cells;
    cells[1].querySelector('small').textContent = data.period;
    color(cells[2].firstElementChild, data.stock, '%');
    cells[2].lastElementChild.textContent = data.quotes;
    cells[3].firstElementChild.textContent = signed(data.soxx) + '%';
    cells[4].firstElementChild.textContent = signed(data.spy) + '%';
    color(cells[3].lastElementChild, data.vsSOXX, ' pp');
    color(cells[4].lastElementChild, data.vsSPY, ' pp');
  }
  function setup(id, prefix) {
    const section = byId(id);
    const perf = prefix === 'perf';
    const body = section.querySelector('tbody');
    const more = section.querySelector('button');
    const caption = byId(prefix + '-caption');
    const controls = section.querySelector('.hist-filters');
    const rows = Array.from(body.rows, row => {
      const d = row.dataset;
      const info = JSON.parse(perf ? d.periods : d.scores);
      const score = !perf && row.cells[2].querySelector('summary');
      return {row, info, d, score, title:score ? score.textContent : ''};
    });
    const limit = 8;
    let all = false;
    function display() {
      const symbol = value(prefix + '-ticker');
      const group = value(prefix + '-list');
      const sort = value(prefix + '-sort');
      const windowKey = value('perf-window');
      let pending = 0, missing = 0;
      const matches = [];
      for (const item of rows) {
        const {row, d, info, score, title} = item;
        row.hidden = true;
        if (perf) {
          if ((symbol && d.symbol !== symbol) || (group && d.group !== group)) continue;
          const data = info[windowKey];
          if (data === 'pending') { pending++; continue; }
          if (typeof data !== 'object') { missing++; continue; }
          updateReturn(row, data);
          item.rank = sort === 'worst' ? -data.stock : data[sort];
        } else {
          if ((symbol && !(symbol in info)) || (group && d.status !== group)) continue;
          item.rank = symbol ? info[symbol] : Math.max(-1, ...Object.values(info));
          if (score) score.textContent = symbol ? symbol + '  ' + item.rank : title;
        }
        matches.push(item);
      }
      matches.sort((a, b) => {
        const dateOrder = b.d.day.localeCompare(a.d.day);
        if (sort === 'old') return -dateOrder;
        if (sort === 'new') return dateOrder;
        return b.rank - a.rank || dateOrder;
      });
      const n = matches.length;
      const shown = all ? n : Math.min(limit, n);
      for (const {row} of matches.slice(0, shown)) {
        row.hidden = false;
        body.append(row);
      }
      section.querySelector('.table-wrap').hidden = !n;
      more.hidden = n <= limit;
      more.textContent = all ? 'Show fewer' : 'Show all ' + n + (perf ? ' comparisons' : ' reviews');
      more.setAttribute('aria-expanded', String(all));
      let message = n ? 'Showing ' + shown + ' of ' + count(n, perf ? 'comparison' : 'review') : 'No matching reviews';
      if (perf) {
        if (!n) message = 'No complete windows';
        byId('perf-n').textContent = n;
        for (const fund of ['SOXX','SPY']) {
          const wins = matches.filter(item => item.info[windowKey]['vs' + fund] > 0).length;
          byId('perf-' + fund.toLowerCase()).textContent = n ? wins + ' / ' + n : '—';
        }
        if (pending) message += ' · ' + pending + ' pending';
        if (missing) message += ' · ' + missing + ' missing prices';
        if (n) message += ' · pp = stock return minus fund return in percentage points';
      }
      caption.textContent = message;
    }
    controls.addEventListener('change', () => { all = false; display(); });
    more.addEventListener('click', () => {
      all = !all;
      display();
      if (!all) section.scrollIntoView({block:'start'});
    });
    display();
    controls.hidden = false;
    if (perf) section.querySelector('.hist-stats').hidden = false;
  }
  setup('comparisons', 'perf');
  setup('decisions', 'rev');
})();
</script>"""
