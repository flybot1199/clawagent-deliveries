import { jsonResponse } from './_http.mjs';

export async function handler() {
  return jsonResponse(200, {
    status: 'ok',
    service: 'xplat-catalog-api',
    seedVersion: 'seed-v1',
    items: 6,
  });
}
