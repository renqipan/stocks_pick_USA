'use strict';

// Run with node --test tools/test_mcp.js from the repo root after the static build.
const { after, before, test } = require('node:test');
const assert = require('node:assert/strict');
const { once } = require('node:events');
const { readFile } = require('node:fs/promises');
const { createServer } = require('node:http');
const mcp = require('../api/mcp.js');

const server = createServer(mcp);

before(async () => {
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
});
after(() => server.close());

async function rpc(method, params = {}, modern = false) {
  const headers = { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' };
  if (modern) {
    headers['MCP-Protocol-Version'] = '2026-07-28';
    headers['Mcp-Method'] = method;
    if (params.name) headers['Mcp-Name'] = params.name;
    params._meta = {
      'io.modelcontextprotocol/protocolVersion': '2026-07-28',
      'io.modelcontextprotocol/clientCapabilities': {},
      'io.modelcontextprotocol/clientInfo': { name: 'test-client', version: '1' },
    };
  }
  const response = await fetch('http://127.0.0.1:' + server.address().port + '/api/mcp', {
    method: 'POST', headers, body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
  });
  const payload = await response.json();
  assert.equal(response.status, 200, JSON.stringify(payload.error));
  assert.equal(payload.id, 1);
  assert.equal(payload.error, undefined);
  if (modern) assert.equal(payload.result.resultType, 'complete');
  return payload.result;
}

async function call(name, args, modern = false) {
  const result = await rpc('tools/call', { name, arguments: args }, modern);
  assert.ok(!result.isError, result.content[0].text);
  assert.deepEqual(result.content, [{ type: 'text', text: JSON.stringify(result.structuredContent) }]);
  return result.structuredContent;
}

test('both protocol families advertise six read-only tools and retrieval schemas', async () => {
  const init = await rpc('initialize', { protocolVersion: '2025-11-25' });
  assert.equal(init.protocolVersion, '2025-11-25');
  assert.deepEqual((await rpc('server/discover', {}, true)).capabilities, init.capabilities);
  const { tools } = await rpc('tools/list');
  assert.deepEqual((await rpc('tools/list', {}, true)).tools, tools);
  assert.ok(tools.every(t => t.annotations.readOnlyHint && !t.annotations.destructiveHint));
  assert.deepEqual(tools.map(t => t.name).sort(),
    ['fetch', 'get_changes', 'get_coverage', 'get_history', 'get_stock', 'search']);
  for (const [name, arg] of [['search', 'query'], ['fetch', 'id']]) {
    const tool = tools.find(t => t.name === name);
    assert.deepEqual(tool.inputSchema.required, [arg]);
    assert.deepEqual(Object.keys(tool.inputSchema.properties), [arg]);
    assert.equal(tool.outputSchema.type, 'object');
  }
});

test('search ranks exact tickers and matches issuers, sectors and earnings topics', async () => {
  const { stocks } = await call('get_coverage', {});
  const queries = stocks.flatMap(({ ticker, company }) => [ticker, company]
    .map(term => [term, 'stocks/' + ticker.toLowerCase()]));
  queries.push(['$MU', 'stocks/mu'], ['nVdA', 'stocks/nvda'], ['memory storage', 'sectors/memory']);
  for (const [query, expected] of queries) {
    const { results } = await call('search', { query });
    assert.equal(results[0]?.id, expected, query);
    assert.deepEqual(Object.keys(results[0]).sort(), ['id', 'title', 'url']);
    assert.equal(results[0].url, 'https://investai-three.vercel.app/' + expected);
  }
  const { results } = await call('search', { query: 'What did Micron report for Q1 earnings?' }, true);
  assert.ok(results.length <= 8 && results.some(item => item.id === 'research/mu/fy2027-q1'));
  assert.deepEqual(await call('search', { query: 'qzxvmissingdocument' }), { results: [] });
});

test('every covered ticker resolves to its profile and body-only terms find reports', async () => {
  const coverage = await call('get_coverage', {});
  for (const { ticker, url } of coverage.stocks) {
    const { results } = await call('search', { query: ticker });
    assert.equal(results[0].url, url);
  }
  const { results } = await call('search', { query: 'hyperscalers' });
  assert.ok(results.some(doc => doc.id === 'capital-flow'));
});

test('every published document can be fetched verbatim with citation and review dates', async () => {
  const index = JSON.parse(await readFile('data/v1/search.json', 'utf8'));
  assert.ok(index.documents.length > 0);
  for (const { id, title, url, markdown } of index.documents) {
    const response = await call('fetch', { id }, true);
    const text = await readFile('data/v1/briefs/' + id + '.md', 'utf8');
    assert.ok(text.trim().length > 0);
    assert.deepEqual(response, {
      id, title, text, url, metadata: {
        as_of: index.as_of, research_cutoff: index.research_cutoff, quote_date: index.quote_date, markdown,
      },
    });
  }
});

test('retrieval rejects malformed input, out-of-scope IDs and URLs', async () => {
  for (const args of [{}, { query: ' ' }, { query: 5 }, { query: 'x'.repeat(513) }, { query: 'MU', limit: 5 }]) {
    assert.equal((await rpc('tools/call', { name: 'search', arguments: args })).isError, true);
  }
  for (const id of [undefined, null, ['stocks/mu'], 'unknown', '../manifest.json', 'https://example.com/']) {
    const result = await rpc('tools/call', { name: 'fetch', arguments: { id } });
    assert.equal(result.isError, true);
    assert.match(result.content[0].text, /Unknown document/);
  }
});

test('existing coverage, stock, multi-review changes and history tools still work', async () => {
  const coverage = await call('get_coverage', {});
  const stock = await call('get_stock', { ticker: 'mu' });
  assert.equal(stock.ticker, 'MU');
  assert.equal(stock.as_of, coverage.as_of);
  assert.ok((await call('get_changes', {})).changes.every(row => row.observed_at));
  assert.equal((await call('get_history', { limit: 1 })).reviews.length, 1);
});
