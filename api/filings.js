'use strict';

// SEC company_tickers.json, limited to the 29 companies covered by SiliconScope.
const issuers = {
  ACMR: '0001680062', ADI: '0000006281', AEHR: '0001040470', ALAB: '0001736297',
  AMAT: '0000006951', AMD: '0000002488', ASML: '0000937966', AVGO: '0001730168',
  CAMT: '0001109138', COHR: '0000820318', CRDO: '0001807794', FORM: '0001039399',
  GFS: '0001709048', INTC: '0000050863', KLAC: '0000319201', LITE: '0001633978',
  LRCX: '0000707549', MRVL: '0001835632', MU: '0000723125', NVDA: '0001045810',
  NXPI: '0001413447', ONTO: '0000704532', PDFS: '0001120914', POET: '0001437424',
  QCOM: '0000804328', SNDK: '0002023554', TSM: '0001046179', TXN: '0000097476',
  VICR: '0000751978',
};
const forms = new Set(['10-Q', '10-K', '20-F', '6-K', '8-K'].flatMap(form => [form, form + '/A']));
const cache = new Map();
const ttl = 900;
let nextRequest = 0;

async function loadFilings(cik) {
  const response = await fetch(`https://data.sec.gov/submissions/CIK${cik}.json`, {
    headers: {
      'User-Agent': process.env.SEC_USER_AGENT || 'SiliconScope Research/1.0 (+https://investai-three.vercel.app/)',
      Accept: 'application/json',
    },
    redirect: 'error',
    signal: AbortSignal.timeout(15_000),
  });
  if (!response.ok) throw new Error('EDGAR unavailable');
  const data = await response.json();
  const recent = data.filings?.recent;
  if (data.cik !== cik || !Array.isArray(recent?.form)) throw new Error('Unexpected SEC response');

  // EDGAR returns parallel arrays in reverse filing order.
  const filings = [];
  for (let i = 0; i < recent.form.length && filings.length < 12; i++) {
    const form = recent.form[i];
    if (!forms.has(form)) continue;
    const date = recent.filingDate[i];
    // A filing accepted after the EDGAR cutoff can carry the next business day's date.
    const timestamp = recent.acceptanceDateTime?.[i];
    const accepted_at = Number.isFinite(Date.parse(timestamp)) ? new Date(timestamp).toISOString() : null;
    const accession = recent.accessionNumber[i];
    const file = recent.primaryDocument[i];
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^\d{10}-\d{2}-\d{6}$/.test(accession) ||
        !/^[\w.-]+\.html?$/i.test(file)) continue;
    const url = `https://www.sec.gov/Archives/edgar/data/${Number(cik)}/${accession.replaceAll('-', '')}/${file}`;
    filings.push({ form, date, accepted_at, url, accession });
  }
  if (!filings.length) throw new Error('No usable filings');
  return { as_of: new Date().toISOString(), filings };
}

// Coalesce concurrent reads and space upstream calls below EDGAR's per-second limit.
function lookup(cik) {
  const now = Date.now();
  if (cache.get(cik)?.expires > now) return cache.get(cik).promise;
  const wait = Math.max(0, nextRequest - now);
  nextRequest = now + wait + 125;
  const entry = { expires: now + ttl * 1000 };
  entry.promise = new Promise(resolve => setTimeout(resolve, wait))
    .then(() => loadFilings(cik))
    .catch(() => {
      entry.expires = Date.now() + 30_000;
      return null;
    });
  cache.set(cik, entry);
  return entry.promise;
}

module.exports = async function filings(req, res) {
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  function send(status, body) {
    res.statusCode = status;
    res.end(req.method === 'HEAD' ? undefined : JSON.stringify(body));
  }
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    res.setHeader('Allow', 'GET, HEAD');
    return send(405, { error: 'Use GET or HEAD.' });
  }
  const query = new URL(req.url, 'https://investai-three.vercel.app').searchParams;
  const ticker = query.get('ticker')?.toUpperCase();
  if (query.size !== 1 || !Object.hasOwn(issuers, ticker)) {
    return send(400, { error: 'Supply one covered company ticker.' });
  }
  const result = await lookup(issuers[ticker]);
  if (!result) {
    res.setHeader('Retry-After', '30');
    return send(503, { error: 'SEC filings temporarily unavailable.' });
  }
  res.setHeader('Cache-Control', 'public, max-age=60');
  res.setHeader('Vercel-CDN-Cache-Control', `public, s-maxage=${ttl}, stale-while-revalidate=300`);
  return send(200, result);
};
