# Decision archive

`tools/history.py` reads the archived reviews, frozen closing prices, the project watchlist CSV and the current research feed. The main site build calls `generate(root, feed)` to render the body of `/history` and write `data/v1/history.json`. It works offline, including in shallow checkouts. From the project root, rebuild and test with

```sh
python3 tools/build.py
python3 -m unittest -v tools.test_research
```

## Review dates

`reviews.json` records the fields used by the archive from each version of `market_feed.json` in Git. Versions are ordered oldest first. The daily review table uses the final revision of each date. The JSON includes earlier versions with source links. The current feed is appended during the build if it differs from the last archived review. No trade is inferred from any ranking. Older reviews without a separate actionable list use null. An explicit empty list records zero entries.

After a new review has been committed, refresh the compact input from a full checkout before replacing the current feed. Use the last committed review hash as the second argument. To reproduce the original archive, run

```sh
python3 - <<'PY'
from pathlib import Path
from tools.history import extract_revisions
extract_revisions(Path("."), "158fa2a7c86a08cba59b2b5f64fc4ba1415c363d")
PY
```

## Prices

`reference_closes.json` retains a US session calendar, the observations needed by the current watchlist and the latest close for each covered symbol. The original capture covers June 2 through December 18, 2026. The first eligible watchlist date is June 1. We checked the end prices against [Stock Analysis](https://stockanalysis.com/etf/soxx/history/). Use the Yahoo Finance **Close** field from the per-symbol links in the file. It already accounts for the [KLA split](https://www.sec.gov/Archives/edgar/data/319201/000119312526212093/d116682d8k.htm) and [SOXX split](https://www.ishares.com/us/literature/sai/sai-ishares-trust-3-31.pdf#page=3). Using adjusted close would also include distributions, changing the definition of the statistic.

When extending coverage, refresh the full series on a consistent split basis. Supply complete USD regular-session prices for SPY, SOXX and watchlist companies as a JSON object keyed by ticker, then by ISO date, with numeric values. Reconcile the ETF sessions with the US trading calendar. Check for new corporate actions and update split references in `freeze_prices` when relevant. Import after updating the watchlist, using a local data file such as `/tmp/daily-closes.json`.

```sh
python3 - <<'PY'
import json
from pathlib import Path
from tools.history import freeze_prices
freeze_prices(Path("."), json.loads(Path("/tmp/daily-closes.json").read_text()))
PY
```

Rebuild the site after refreshing either input. Inspect the source diff for changes to past dates and verify the reason before publishing.

## Interpretation and checks

One observation is a named CSV row on its original date. A company can appear in multiple lists, and windows may overlap. The log includes the [November 23 longer-term list](https://github.com/renqipan/stocks_pick_USA/blob/c76bb96905a511ebecfb46e6830ba611ca0ed4cd/market_feed.json) withdrawn in a later revision that day. The two earliest Git reviews predate the CSV. Their ranking history is retained without returns. A `NONE` log row is a skipped buy list and never receives prices.

The first US close strictly after the watchlist date is a reproducible starting reference. We take the first US close on or after the calendar anniversary, capped to month end if needed. All three instruments must have prices on those exact dates. Pending periods, outside-coverage dates and missing bars produce distinct statuses. The stock and benchmark returns use 100 × (end / start − 1). Relative returns subtract the fund return in percentage points before rounding. The figures describe watchlist price changes without dividends, costs or taxes. They do not measure a traded portfolio.

For the December 20 release, the 27 review dates include 13 empty buy lists. The comparison counts are 56 at one week, 47 at one month, 39 at three months, 25 at six months and zero at twelve months. To check the interface, change each horizon, combine a list filter with a ticker, and sort by benchmark difference. In the archive, select a scored company and expand one review to inspect the other scores and linked sources.
