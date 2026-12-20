# SiliconScope MCP

Connect a Streamable HTTP client to [https://investai-three.vercel.app/api/mcp](https://investai-three.vercel.app/api/mcp). The public endpoint accepts JSON-RPC POSTs. No credentials, cookies or sessions are required. It only reads the published research snapshot bundled with this deployment.

| Tool | Arguments | Result |
| --- | --- | --- |
| `get_coverage` | `{}` | Covered symbols, quote date, research cutoff and data links |
| `get_stock` | `{"ticker":"NVDA"}` | One stock from the current coverage manifest |
| `get_changes` | `{}` | Changes since the prior review |
| `get_history` | `{"series":"observations","offset":0,"limit":5}` | Reviews or observations in reverse archive order, with dates and methodology |

History defaults to `reviews`, offset 0 and five entries. Use `observations` for watchlist outcomes. Follow `next_offset` until it is null. Pages accept 1–10 entries. The [full archive](https://investai-three.vercel.app/data/v1/history.json) includes the underlying price series.

Check the quote date and research cutoff before using an observation. A watchlist entry records a research decision. It does not establish that a trade occurred. Cite the source links in the records.

## Try a request

The [2026-07-28 Streamable HTTP binding](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http) carries metadata on each request. Use `server/discover` for server capabilities and `tools/list` for input schemas. The server also accepts [2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports), 2025-06-18 and 2025-03-26 clients with the `initialize` handshake.

```sh
curl -sS https://investai-three.vercel.app/api/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2026-07-28' \
  -H 'Mcp-Method: tools/call' \
  -H 'Mcp-Name: get_stock' \
  --data '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {
      "_meta": {
        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
        "io.modelcontextprotocol/clientInfo": {"name": "research-client", "version": "1"},
        "io.modelcontextprotocol/clientCapabilities": {}
      },
      "name": "get_stock",
      "arguments": {"ticker": "NVDA"}
    }
  }'
```

Read `result.structuredContent` or the equivalent JSON in `result.content[0].text`. Check for JSON-RPC `error` and `result.isError` first. Requests are limited to 16 KiB. Browser requests must be same-origin. The server returns one JSON response per request and HTTP 202 for accepted notifications. GET and DELETE return 405.

## Local smoke test

Generate the site's `data/v1` files first. From the repository root, run the following command with Node.js 22 or later.

```sh
node -e "require('node:http').createServer(require('./api/mcp.js')).listen(4174, '127.0.0.1')"
```

Repeat the example using `http://127.0.0.1:4174/api/mcp`. Check that the response matches `data/v1/stocks/NVDA.json`. In Vercel, keep `data/v1/**/*.json` in the function's [included files](https://vercel.com/kb/guide/how-can-i-use-files-in-serverless-functions). Refreshing the bundled research requires a new deployment.
