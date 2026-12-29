import http from 'node:http';
import { handler as healthHandler } from './functions/health.mjs';
import { handler as itemsHandler } from './functions/items.mjs';
import { handler as slowHandler } from './functions/slow.mjs';

const ROUTES = new Map([
  ['/api/health', { method: 'GET', handler: healthHandler }],
  ['/api/items', { method: 'GET', handler: itemsHandler }],
  ['/api/slow', { method: 'GET', handler: slowHandler }],
]);

function sendJson(res, statusCode, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(statusCode, {
    'content-type': 'application/json; charset=utf-8',
    'cache-control': 'no-store',
    'content-length': Buffer.byteLength(body),
  });
  res.end(body);
}

export function createServer() {
  return http.createServer(async (req, res) => {
    const url = new URL(req.url || '/', 'http://127.0.0.1');
    const route = ROUTES.get(url.pathname);
    if (!route) {
      sendJson(res, 404, { error: 'not_found', path: url.pathname });
      return;
    }
    if (req.method !== route.method) {
      res.setHeader('allow', route.method);
      sendJson(res, 405, { error: 'method_not_allowed', method: req.method });
      return;
    }
    const event = {
      rawPath: url.pathname,
      rawQueryString: url.search.replace(/^\?/, ''),
      queryStringParameters: Object.fromEntries(url.searchParams.entries()),
      headers: req.headers,
      requestContext: { http: { method: req.method, path: url.pathname } },
    };
    try {
      const result = await route.handler(event, {});
      const headers = { ...(result.headers || {}) };
      res.writeHead(result.statusCode || 200, headers);
      res.end(result.body ?? '');
    } catch (error) {
      sendJson(res, 500, { error: 'internal_error', message: String(error?.message || error) });
    }
  });
}

const isMain = process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href;

if (isMain) {
  const port = Number(process.env.PORT || 3001);
  const host = process.env.HOST || '127.0.0.1';
  const server = createServer();
  server.listen(port, host, () => {
    console.log(`[dev-server] listening on http://${host}:${port}`);
  });
  const shutdown = () => server.close(() => process.exit(0));
  process.on('SIGTERM', shutdown);
  process.on('SIGINT', shutdown);
}
