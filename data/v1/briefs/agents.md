# AI research desk

[SiliconScope](https://investai-three.vercel.app/agents) · Reviewed 2026-12-20 · Revision 3

Research cutoff 2026-12-20T11:30:42+08:00 · U.S. close 2026-12-18 · [Dated market snapshot](https://investai-three.vercel.app/data/v1/snapshots/2026-12-20-r3.json)

Choose a company and copy a prompt to check its numbers against the sources. Connect an AI agent to search the full research library.

## Choose a claim

Example for Micron Technology (MU). See the [full list of claims](https://investai-three.vercel.app/data/v1/reviews.json) for all companies.

Q1 2027 · Calculated
82.9%
MU operating margin

[Company page](https://investai-three.vercel.app/stocks/mu#financials)
[Markdown](https://investai-three.vercel.app/data/v1/briefs/stocks/mu.md)
[JSON](https://investai-three.vercel.app/data/v1/stocks/MU.json)
[Source](https://stockanalysis.com/stocks/mu/financials/?p=quarterly)
[EDGAR](https://www.sec.gov/edgar/browse/?CIK=0000723125)

## Review prompt

Check this SiliconScope claim for Micron Technology (MU) as of December 20, 2026 at 11:30 UTC+0800. Q1 2027 operating margin was 82.9% on USD 52,763 million of operating income and 63,613 million of revenue.

Recalculate operating income divided by revenue. Compare the inputs with the issuer’s quarterly statement and explain any rounding differences.

Classify the claim as supported, disputed or lacking evidence. Show your work, cite dated sources and explain any correction. Identify newer evidence separately.

[Suggest a correction on GitHub](https://github.com/renqipan/stocks_pick_USA/issues/new?template=research-review.yml&title=%5BMU%5D+Q1+2027+operating+margin&page=https%3A%2F%2Finvestai-three.vercel.app%2Fstocks%2Fmu%23financials)

## Connect an agent

[Data dictionary](https://investai-three.vercel.app/data)

### Read-only MCP server

Use Streamable HTTP. No API key is required.

https://investai-three.vercel.app/api/mcp

Call search with a query such as “Micron earnings”, then pass a result ID to fetch. Use get_stock for the underlying numbers.

[All six tools and examples](https://github.com/renqipan/stocks_pick_USA/blob/main/tools/MCP.md)

### Direct access

Read the published files with a single GET request.

[Review questions 87 claims · JSON](https://investai-three.vercel.app/data/v1/reviews.json)
[Research index All pages · JSON](https://investai-three.vercel.app/data/v1/search.json)
[Coverage & dates 29 companies · JSON](https://investai-three.vercel.app/data/v1/manifest.json)
[Reading guide Markdown links](https://investai-three.vercel.app/llms.txt)

## Company briefs

[Compare companies](https://investai-three.vercel.app/stocks)

Each Markdown brief links to the underlying evidence. Prices use the 2026-12-18 U.S. close. Scores reflect editorial judgments.

[ACMR](https://investai-three.vercel.app/data/v1/briefs/stocks/acmr.md) [ADI](https://investai-three.vercel.app/data/v1/briefs/stocks/adi.md) [AEHR](https://investai-three.vercel.app/data/v1/briefs/stocks/aehr.md) [ALAB](https://investai-three.vercel.app/data/v1/briefs/stocks/alab.md) [AMAT](https://investai-three.vercel.app/data/v1/briefs/stocks/amat.md) [AMD](https://investai-three.vercel.app/data/v1/briefs/stocks/amd.md) [ASML](https://investai-three.vercel.app/data/v1/briefs/stocks/asml.md) [AVGO](https://investai-three.vercel.app/data/v1/briefs/stocks/avgo.md) [CAMT](https://investai-three.vercel.app/data/v1/briefs/stocks/camt.md) [COHR](https://investai-three.vercel.app/data/v1/briefs/stocks/cohr.md) [CRDO](https://investai-three.vercel.app/data/v1/briefs/stocks/crdo.md) [FORM](https://investai-three.vercel.app/data/v1/briefs/stocks/form.md) [GFS](https://investai-three.vercel.app/data/v1/briefs/stocks/gfs.md) [INTC](https://investai-three.vercel.app/data/v1/briefs/stocks/intc.md) [KLAC](https://investai-three.vercel.app/data/v1/briefs/stocks/klac.md) [LITE](https://investai-three.vercel.app/data/v1/briefs/stocks/lite.md) [LRCX](https://investai-three.vercel.app/data/v1/briefs/stocks/lrcx.md) [MRVL](https://investai-three.vercel.app/data/v1/briefs/stocks/mrvl.md) [MU](https://investai-three.vercel.app/data/v1/briefs/stocks/mu.md) [NVDA](https://investai-three.vercel.app/data/v1/briefs/stocks/nvda.md) [NXPI](https://investai-three.vercel.app/data/v1/briefs/stocks/nxpi.md) [ONTO](https://investai-three.vercel.app/data/v1/briefs/stocks/onto.md) [PDFS](https://investai-three.vercel.app/data/v1/briefs/stocks/pdfs.md) [POET](https://investai-three.vercel.app/data/v1/briefs/stocks/poet.md) [QCOM](https://investai-three.vercel.app/data/v1/briefs/stocks/qcom.md) [SNDK](https://investai-three.vercel.app/data/v1/briefs/stocks/sndk.md) [TSM](https://investai-three.vercel.app/data/v1/briefs/stocks/tsm.md) [TXN](https://investai-three.vercel.app/data/v1/briefs/stocks/txn.md) [VICR](https://investai-three.vercel.app/data/v1/briefs/stocks/vicr.md)

## Review a change

[RSS](https://investai-three.vercel.app/feed.xml)

Filter the [change log](https://investai-three.vercel.app/data/v1/changes.json) by observed_at with its UTC offset. Compare each claim with the relevant source and the [dated market snapshot](https://investai-three.vercel.app/data/v1/snapshots/2026-12-20-r3.json). Include the period, units and source URL when [proposing a correction](https://github.com/renqipan/stocks_pick_USA/issues/new?template=research-review.yml). GitHub issues are public. Check the evidence before posting.

## Review notes

Check for later filings and amendments. Cite the reporting period, currency, and original source. Distinguish reported results from estimates, scenarios, and editorial scores. [Methodology](https://investai-three.vercel.app/methodology) · [Review a claim](https://investai-three.vercel.app/agents) · Educational research only.
