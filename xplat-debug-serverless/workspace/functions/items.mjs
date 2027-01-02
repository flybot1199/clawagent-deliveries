import { readFileSync } from 'node:fs';
import { jsonResponse } from './_http.mjs';

const SEED_PATH = new URL('../data/items.json', import.meta.url);

function loadSeedItems() {
  return JSON.parse(readFileSync(SEED_PATH, 'utf8'));
}

export async function handler(event = {}) {
  const params = event.queryStringParameters || {};
  const category = typeof params.category === 'string' ? params.category.trim() : '';
  const all = loadSeedItems();
  const allowed = new Set(['compute', 'gateway', 'storage']);
  if (category && category !== 'all' && !allowed.has(category)) {
    return jsonResponse(400, {
      error: 'invalid_category',
      message: 'category must be one of: all, compute, gateway, storage',
    });
  }
  const items = category && category !== 'all'
    ? all.filter((item) => item.category === category)
    : all;
  return jsonResponse(200, {
    items,
    total: items.length,
    seedVersion: 'seed-v1',
  });
}
