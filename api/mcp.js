'use strict';

// Stateless Streamable HTTP. All tools read the same published snapshot as the site.
const { readFile } = require('node:fs/promises');
const { join } = require('node:path');

const CURRENT = '2026-07-28';
const LEGACY = ['2025-11-25', '2025-06-18', '2025-03-26'];
const supportedVersions = [CURRENT, ...LEGACY];
const serverInfo = { name: 'siliconscope', version: '1.0.0' };
const capabilities = { tools: {} };
const instructions = 'Dated semiconductor research. Cite the linked sources and distinguish quote dates, review dates, estimates and reported figures.';
const PREFIX = 'io.modelcontextprotocol/';
const MAX_BYTES = 16384;
const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);

function tool(name, description, properties = {}, required = []) {
  return {
    name, description,
    inputSchema: { type: 'object', properties, required, additionalProperties: false },
    annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false },
  };
}

const tools = [
  tool('get_coverage', 'List covered tickers, review dates and published research links.'),
  tool('get_stock', 'Read one company’s published research and sources. See get_coverage for available symbols.', {
    ticker: { type: 'string', pattern: '^[A-Za-z]{1,5}$', description: 'U.S. ticker, e.g. NVDA' },
  }, ['ticker']),
  tool('get_changes', 'Read changes since the previous research snapshot.'),
  tool('get_history', 'Page through dated reviews or watchlist observations with benchmark results, newest entries first.', {
    series: { type: 'string', enum: ['reviews', 'observations'], default: 'reviews' },
    offset: { type: 'integer', minimum: 0, default: 0 },
    limit: { type: 'integer', minimum: 1, maximum: 10, default: 5 },
  }),
];

async function readPublished(file) {
  return JSON.parse(await readFile(join(process.cwd(), 'data', 'v1', file), 'utf8'));
}

function toolError(text) {
  return { isError: true, content: [{ type: 'text', text }] };
}

async function runTool(definition, args) {
  if (Object.keys(args).some(key => !Object.hasOwn(definition.inputSchema.properties, key))) {
    return toolError('Unexpected argument. Check tools/list for the input schema.');
  }
  let data;
  switch (definition.name) {
    case 'get_coverage':
      data = await readPublished('manifest.json');
      break;
    case 'get_stock': {
      if (typeof args.ticker !== 'string' || !/^[A-Za-z]{1,5}$/.test(args.ticker)) {
        return toolError('Supply one U.S. ticker from get_coverage.');
      }
      const ticker = args.ticker.toUpperCase();
      const manifest = await readPublished('manifest.json');
      if (!manifest.stocks.some(stock => stock.ticker === ticker)) {
        return toolError('Ticker outside current coverage. Check get_coverage.');
      }
      data = await readPublished('stocks/' + ticker + '.json');
      break;
    }
    case 'get_changes':
      data = await readPublished('changes.json');
      break;
    case 'get_history': {
      const { series = 'reviews', offset = 0, limit = 5 } = args;
      if (!['reviews', 'observations'].includes(series) || !Number.isSafeInteger(offset) || offset < 0 ||
          !Number.isInteger(limit) || limit < 1 || limit > 10) {
        return toolError('Use reviews or observations, a nonnegative integer offset and an integer limit of 1–10.');
      }
      const { prices, reviews, observations, ...metadata } = await readPublished('history.json');
      const rows = series === 'reviews' ? reviews : observations;
      const page = rows.reverse().slice(offset, offset + limit);
      data = {
        ...metadata, series, order: 'reverse archive order', offset, total: rows.length,
        next_offset: offset + page.length < rows.length ? offset + page.length : null,
        [series]: page,
      };
      break;
    }
  }
  return { content: [{ type: 'text', text: JSON.stringify(data) }], structuredContent: data };
}

async function parseRequest(req) {
  // Vercel can supply a parsed body. Plain node:http supplies a stream.
  if (Number(req.headers['content-length']) > MAX_BYTES) throw new RangeError();
  const body = req.body;
  if (body !== undefined) {
    const raw = typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body);
    if (Buffer.byteLength(raw) > MAX_BYTES) throw new RangeError();
    return JSON.parse(raw);
  }
  const chunks = [];
  let bytes = 0;
  for await (const chunk of req.iterator({ destroyOnReturn: false })) {
    bytes += chunk.length;
    if (bytes > MAX_BYTES) throw new RangeError();
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

function validOrigin({ origin, host }) {
  if (origin === undefined) return true;
  if (!host) return false;
  if (/^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/.test(host)) return origin === 'http://' + host;
  return origin === 'https://' + host;
}

function decodeName(value) {
  if (!value?.startsWith('=?base64?') || !value.endsWith('?=')) return value;
  const encoded = value.slice(9, -2);
  const bytes = Buffer.from(encoded, 'base64');
  return bytes.toString('base64') === encoded ? bytes.toString('utf8') : null;
}

module.exports = async function mcp(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  let id;
  function send(status, payload) {
    res.statusCode = status;
    res.setHeader('Content-Type', 'application/json; charset=utf-8');
    res.end(JSON.stringify({ jsonrpc: '2.0', id, ...payload }));
  }
  const fail = (status, code, message, data) => send(status, { error: { code, message, data } });
  const { headers } = req;
  if (!validOrigin(headers)) return fail(403, -32600, 'Forbidden origin');
  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return fail(405, -32600, 'POST required');
  }
  if (!/^application\/json\s*(;|$)/i.test(headers['content-type'] || '')) {
    return fail(415, -32600, 'Expected application/json');
  }
  let message;
  try {
    message = await parseRequest(req);
  } catch (error) {
    if (error instanceof RangeError) return fail(413, -32600, 'Request exceeds 16 KiB');
    return fail(400, -32700, 'Parse error');
  }
  if (!isObject(message) || message.jsonrpc !== '2.0' || typeof message.method !== 'string' ||
      !message.method || 'result' in message || 'error' in message ||
      ('id' in message && typeof message.id !== 'string' && !Number.isSafeInteger(message.id))) {
    return fail(400, -32600, 'Invalid request');
  }
  id = message.id;
  const { method, params = {} } = message;
  if (!isObject(params) || ('_meta' in params && !isObject(params._meta))) {
    return fail(400, -32602, 'Invalid params');
  }

  const version = headers['mcp-protocol-version'];
  const metaVersion = params._meta?.[PREFIX + 'protocolVersion'];
  if (version !== undefined && !supportedVersions.includes(version)) {
    return fail(400, -32022, 'Unsupported protocol version', { supported: supportedVersions, requested: version });
  }
  const modern = version === CURRENT;
  if (modern && (!metaVersion || !isObject(params._meta[PREFIX + 'clientCapabilities']))) {
    return fail(400, -32602, 'Missing protocol version or client capabilities in params._meta');
  }
  const named = ['tools/call', 'prompts/get', 'resources/read'].includes(method);
  const name = method === 'resources/read' ? params.uri : params.name;
  if ((modern && (!headers['mcp-method'] || (named && !headers['mcp-name']))) ||
      (metaVersion !== undefined && metaVersion !== version) ||
      ('mcp-method' in headers && headers['mcp-method'] !== method) ||
      ('mcp-name' in headers && (!named || decodeName(headers['mcp-name']) !== name))) {
    return fail(400, -32020, 'Header mismatch');
  }
  if (id === undefined) {
    if (!method.startsWith('notifications/')) return fail(400, -32600, 'Request ID required');
    res.statusCode = 202;
    return res.end();
  }

  const done = result => send(200, { result: modern
    ? { resultType: 'complete', _meta: { [PREFIX + 'serverInfo']: serverInfo }, ...result }
    : result });
  switch (method) {
    case 'initialize': {
      if (modern || typeof params.protocolVersion !== 'string') return fail(400, -32602, 'Expected a legacy protocol version');
      const protocolVersion = LEGACY.includes(params.protocolVersion) ? params.protocolVersion : LEGACY[0];
      return done({ protocolVersion, capabilities, serverInfo, instructions });
    }
    case 'server/discover':
      return done({ supportedVersions, capabilities, instructions });
    case 'ping':
      return done({});
    case 'tools/list':
      return done({ tools });
    case 'tools/call': {
      const definition = tools.find(t => t.name === params.name);
      if (!definition || ('arguments' in params && !isObject(params.arguments))) {
        return fail(400, -32602, 'Unknown tool or invalid arguments');
      }
      try {
        return done(await runTool(definition, params.arguments || {}));
      } catch {
        return done(toolError('Published research is unavailable. Please retry later.'));
      }
    }
    default:
      return fail(modern ? 404 : 200, -32601, 'Method not found');
  }
};
