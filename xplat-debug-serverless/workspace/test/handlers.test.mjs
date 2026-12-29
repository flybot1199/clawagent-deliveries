import test from 'node:test';
import assert from 'node:assert/strict';
import { handler as healthHandler } from '../functions/health.mjs';
import { handler as itemsHandler } from '../functions/items.mjs';
import { handler as slowHandler } from '../functions/slow.mjs';

test('test_health_handler_200', async () => {
  const response = await healthHandler({});
  assert.equal(response.statusCode, 200);
  const body = JSON.parse(response.body);
  assert.equal(body.status, 'ok');
  assert.equal(body.items, 6);
});

test('test_items_handler_returns_6_seed_items', async () => {
  const response = await itemsHandler({});
  assert.equal(response.statusCode, 200);
  const body = JSON.parse(response.body);
  assert.equal(body.total, 6);
  assert.equal(body.items.length, 6);
  assert.equal(new Set(body.items.map((item) => item.id)).size, 6);
});

test('test_items_handler_filters_category', async () => {
  const response = await itemsHandler({ queryStringParameters: { category: 'gateway' } });
  assert.equal(response.statusCode, 200);
  const body = JSON.parse(response.body);
  assert.equal(body.total, 2);
  assert.ok(body.items.every((item) => item.category === 'gateway'));
});

test('test_slow_handler_rejects_invalid_ms', async () => {
  const response = await slowHandler({ queryStringParameters: { ms: 'abc' } });
  assert.equal(response.statusCode, 400);
  assert.equal(JSON.parse(response.body).error, 'invalid_ms');
});

test('test_slow_handler_respects_ms', async () => {
  const started = Date.now();
  const response = await slowHandler({ queryStringParameters: { ms: '60' } });
  const elapsed = Date.now() - started;
  assert.equal(response.statusCode, 200);
  assert.equal(JSON.parse(response.body).waitedMs, 60);
  assert.ok(elapsed >= 55, `expected >=55ms, got ${elapsed}ms`);
});
