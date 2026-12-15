# SiliconScope · Semiconductor Market Intelligence

Static website for US-listed AI data center and semiconductor market intelligence.

## Files

- `index.html` - dashboard, research sections and embedded historical closes.
- `site.css` - layout, responsive tables and light/dark themes.
- `site.js` - hash navigation, search, theme preference and index charts.
- `assets/` - locally served artwork, fonts, logos and license files. See [asset notes](assets/README.md).
- `market_feed.json` - structured research payload used by the dashboard process.
- `vercel.json` - Vercel static deployment headers and routing configuration.

## Local Preview

```bash
python3 -m http.server 4173
```

Then open `http://127.0.0.1:4173/index.html`.

## Updating the report

The HTML contains the dated research snapshot and works without a build step. The JSON is a separate download. When changing dates, keep the overview, report sections, footer and JSON in sync. The four index links contain matching space-separated `data-dates` and `data-closes` lists in trading-day order. The small charts show the full interval. Their colors reflect the final session's change.

## Deploy To Vercel

This is a no-build static site. GitHub `main` is the production source of truth. Connect the repository to Vercel and use the project root as the output directory. `index.html` is the entry point and `vercel.json` supplies the static-site headers. Future production updates should be committed and pushed to GitHub for Vercel to deploy automatically.

## Data Policy

The current dashboard intentionally uses a US-listed universe only. China A-shares are excluded until source coverage and filing comparability meet the same confidence threshold.

Educational information only. Not financial advice.
