# Research data & API

[SiliconScope](https://investai-three.vercel.app/data) · Reviewed 2026-12-20 · Revision 3

Research cutoff 2026-12-20T11:30:42+08:00 · U.S. close 2026-12-18 · [Dated market snapshot](https://investai-three.vercel.app/data/v1/snapshots/2026-12-20-r3.json)

Machine-readable financials, issuer guidance, sales estimates and editorial scores for 29 U.S.-listed semiconductor and infrastructure companies.

Revision 3 · Added the December 18 weekly market review, 20-session comparisons, SEC filing checks and news through December 19 in the U.S. The December 18 closes, earlier estimate observations and conviction scores are unchanged. [Previous version](https://investai-three.vercel.app/data/v1/snapshots/2026-12-20-r2.json)

## Public files

[Subscribe via RSS](https://investai-three.vercel.app/feed.xml)

| Resource | Contents |
| --- | --- |
| [/data/v1/manifest.json](https://investai-three.vercel.app/data/v1/manifest.json) | Coverage, CIKs, dates, missing fields and links |
| [/data/v1/search.json](https://investai-three.vercel.app/data/v1/search.json) | Research index with canonical URLs and Markdown briefs |
| [/data/v1/reviews.json](https://investai-three.vercel.app/data/v1/reviews.json) | Claims, evidence and review questions for every company |
| [/data/v1/events/weekly/2026-12-18/r1.json](https://investai-three.vercel.app/data/v1/events/weekly/2026-12-18/r1.json) | Weekly returns, relative volume, latest SEC forms and news sources |
| [/data/v1/stock.schema.json](https://investai-three.vercel.app/data/v1/stock.schema.json) | JSON Schema for a company record |
| [/data/v1/stocks/MU.json](https://investai-three.vercel.app/data/v1/stocks/MU.json) | Micron financials and review |
| [/data/v1/events/MU/FY27Q1/r1.json](https://investai-three.vercel.app/data/v1/events/MU/FY27Q1/r1.json) | Fixed Micron earnings record, SEC accessions and formulas |
| [/data/v1/changes.json](https://investai-three.vercel.app/data/v1/changes.json) | Score, factor and estimate changes, including unchanged totals |
| [/data/v1/rankings.json](https://investai-three.vercel.app/data/v1/rankings.json) | Current score breakdowns |
| [/data/v1/history.json](https://investai-three.vercel.app/data/v1/history.json) | Historical watchlists and comparisons |
| [/data/v1/snapshots/2026-12-17.json](https://investai-three.vercel.app/data/v1/snapshots/2026-12-17.json) | Previous research snapshot |
| [/data/v1/snapshots/2026-12-20-r3.json](https://investai-three.vercel.app/data/v1/snapshots/2026-12-20-r3.json) | Current dated snapshot |

Use uppercase tickers in JSON paths and lowercase in company page URLs. Start with the manifest, then request a single stock. The complete [market report](https://investai-three.vercel.app/market_feed.json) remains available.

## Read-only tools

Connect an MCP client to https://investai-three.vercel.app/api/mcp over Streamable HTTP. No key is required. Use search and fetch for documents, or get_coverage, get_stock, get_changes and get_history for structured data. [AI research desk](https://investai-three.vercel.app/agents) · [Example requests](https://github.com/renqipan/stocks_pick_USA/blob/main/tools/MCP.md)

```
GET /data/v1/stocks/MU.json
GET /api/filings?ticker=MU
get_stock({"ticker":"MU"})
```

The filings endpoint retrieves recent SEC submissions on demand with a 15-minute cache. If unavailable, check EDGAR directly. Only a reviewed update changes the published snapshot.

## Data dictionary

| Fields | Meaning |
| --- | --- |
| research_cutoff · as_of | Editorial cutoff with UTC offset and local review date. Updates are event-driven. The latest close is 2026-12-18. |
| weekly_review · latest_filing | Price returns exclude dividends. Relative volume compares the last session with the prior 20. The SEC check covers selected forms and amendments. See the [weekly review](https://investai-three.vercel.app/research/weekly/2026-12-18). |
| score_cutoff | When we reviewed the six factors. News can be newer than the scores and analyst estimates. |
| sector · exposure | One primary comparison group per company and one or more supply-chain layers. The manifest links to the latest dated revision. |
| quote · price_history | Regular closes in USD per listed share or ADR. Forward P/E uses estimated EPS. Trailing P/E uses prior earnings. |
| financials.quarters | Reported fiscal periods in reverse order. Amounts ending in _m are millions in financials.currency. EPS is per share. Percentages use percentage units. |
| financials.cash_flow | TTM or full fiscal year. Cash after capex equals operating cash flow less gross capital expenditures. The company may define adjusted free cash flow differently. |
| review.guidance_check | Management midpoint, annual analyst sales estimate and calculated run rate. Read currency and estimate_currency separately. |
| annual_estimate | Fiscal-year analyst estimate and the latest comparable prior observation where available. Observation time may differ from the original publication time. |
| score · score_history | Editorial points and factor history by review date. Unreviewed or unavailable values are null or listed under missing. |
| events · sources | Source IDs resolve to records with filing links and timestamps. First public release times may be unknown. Derived values refer to inputs by ID. |

### Reuse and corrections

Link to the dated source, issuer, reporting period and observation type when citing a figure. Third-party material remains subject to its original terms. No separate redistribution rights are granted. [Review and correction policy](https://investai-three.vercel.app/methodology)

## Ticker files

[ACMR](https://investai-three.vercel.app/data/v1/stocks/ACMR.json) [ADI](https://investai-three.vercel.app/data/v1/stocks/ADI.json) [AEHR](https://investai-three.vercel.app/data/v1/stocks/AEHR.json) [ALAB](https://investai-three.vercel.app/data/v1/stocks/ALAB.json) [AMAT](https://investai-three.vercel.app/data/v1/stocks/AMAT.json) [AMD](https://investai-three.vercel.app/data/v1/stocks/AMD.json) [ASML](https://investai-three.vercel.app/data/v1/stocks/ASML.json) [AVGO](https://investai-three.vercel.app/data/v1/stocks/AVGO.json) [CAMT](https://investai-three.vercel.app/data/v1/stocks/CAMT.json) [COHR](https://investai-three.vercel.app/data/v1/stocks/COHR.json) [CRDO](https://investai-three.vercel.app/data/v1/stocks/CRDO.json) [FORM](https://investai-three.vercel.app/data/v1/stocks/FORM.json) [GFS](https://investai-three.vercel.app/data/v1/stocks/GFS.json) [INTC](https://investai-three.vercel.app/data/v1/stocks/INTC.json) [KLAC](https://investai-three.vercel.app/data/v1/stocks/KLAC.json) [LITE](https://investai-three.vercel.app/data/v1/stocks/LITE.json) [LRCX](https://investai-three.vercel.app/data/v1/stocks/LRCX.json) [MRVL](https://investai-three.vercel.app/data/v1/stocks/MRVL.json) [MU](https://investai-three.vercel.app/data/v1/stocks/MU.json) [NVDA](https://investai-three.vercel.app/data/v1/stocks/NVDA.json) [NXPI](https://investai-three.vercel.app/data/v1/stocks/NXPI.json) [ONTO](https://investai-three.vercel.app/data/v1/stocks/ONTO.json) [PDFS](https://investai-three.vercel.app/data/v1/stocks/PDFS.json) [POET](https://investai-three.vercel.app/data/v1/stocks/POET.json) [QCOM](https://investai-three.vercel.app/data/v1/stocks/QCOM.json) [SNDK](https://investai-three.vercel.app/data/v1/stocks/SNDK.json) [TSM](https://investai-three.vercel.app/data/v1/stocks/TSM.json) [TXN](https://investai-three.vercel.app/data/v1/stocks/TXN.json) [VICR](https://investai-three.vercel.app/data/v1/stocks/VICR.json)

## Review notes

Check for later filings and amendments. Cite the reporting period, currency, and original source. Distinguish reported results from estimates, scenarios, and editorial scores. [Methodology](https://investai-three.vercel.app/methodology) · [Review a claim](https://investai-three.vercel.app/agents) · Educational research only.
