# SiliconScope

[SiliconScope](https://investai-three.vercel.app/) covers selected U.S. semiconductor and infrastructure listings, including ADRs. The static HTML, RSS, sitemap, search catalog and JSON files are committed together. Vercel serves the generated files and two read-only Node functions.

## Preview and checks

Run from the project root with Python 3.10 or newer. The static build and tests use only the standard library.

```sh
python3 -B tools/build.py
python3 -B tools/check_site.py
python3 -B -m unittest tools.test_research tools.test_briefs
node --test tools/test_mcp.js
python3 -B tools/serve.py
```

Open [the local preview](http://127.0.0.1:4173/). The preview supports the same clean HTML links as production. The MCP tests run a local HTTP server with Node.js 22 or later. Use Vercel for the live filing check and MCP service. The stock pages also link directly to EDGAR.

## Updating a review

1. Save the previous dated feed under `data/v1/snapshots/`. Set the new cutoff, review date, quote date, recent market events, rank decisions and weights in `market_feed.json`. Preserve the previous scores and their cutoff. Update the watchlist CSV with research observations, including empty entry decisions.
2. Check primary releases against the periodic filing. Keep currencies, periods, per-share basis and account definitions explicit. Record material discrepancies on the affected financial row. Update `research/financials.json`, `research/prices.json` and the issuer registry. Keep the issuer allowlist in `api/filings.js` synchronized with the registry.
3. Review the dated coverage in `tools/coverage.html`, the assumptions in `tools/longterm.html` and the editorial text and announcement ordering in `tools/build.py`. For a new event, add a source record in `research/events/`, an article, a versioned event path and a corresponding entry in the feed. Published event records and snapshots are immutable. Corrections use a new revision and a reference to the prior version with a reason for the change.
4. Follow the [history refresh instructions](research/history/README.md) for split adjustments, benchmark prices and past review links. Run the checks above and review the rendered pages, including mobile and script-free navigation. Refresh dated test expectations only when the source evidence changes.
5. Commit the inputs and generated public files together. Push to `main` for the connected Vercel deployment. Verify the deployment status, updated review date, clean URLs, JSON, RSS and both API functions.

## Public interfaces

- [Company directory](https://investai-three.vercel.app/stocks), [sectors](https://investai-three.vercel.app/sectors), [rankings](https://investai-three.vercel.app/rankings) and [history](https://investai-three.vercel.app/history)
- [Data dictionary](https://investai-three.vercel.app/data), [manifest](https://investai-three.vercel.app/data/v1/manifest.json) and [schema](data/v1/stock.schema.json)
- [AI research desk](https://investai-three.vercel.app/agents) and [review claims](https://investai-three.vercel.app/data/v1/reviews.json). Choose a ticker and check operating margin, cash after capex or estimated sales. Copying the prompt works locally. Submitting feedback is a separate, public GitHub action.
- [Reading guide](https://investai-three.vercel.app/llms.txt) and [document index](https://investai-three.vercel.app/data/v1/search.json). Each document links to a canonical HTML page and an alternate Markdown brief. Company briefs use the published stock records. Long report tables show up to 60 rows with a link to the original.
- [MCP client examples](tools/MCP.md) for all six read-only tools, including `search` and `fetch`. Keep `data/v1/briefs/` public and bundled with the MCP function.
- `GET /api/filings?ticker=MU` checks recent SEC submissions. The function uses a 15-minute cache. Operators can set `SEC_USER_AGENT` to supply a contact address. New filings never change a published rating automatically.

User selections live in browser storage. Third-party data retains its original terms. See [asset notes](assets/README.md) for local fonts, logos and artwork.
