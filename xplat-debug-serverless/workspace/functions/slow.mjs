import { jsonResponse } from './_http.mjs';

export const DEFAULT_DELAY_MS = 1400;
export const MAX_DELAY_MS = 5000;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function handler(event = {}) {
  const params = event.queryStringParameters || {};
  const raw = params.ms;
  let delayMs = DEFAULT_DELAY_MS;
  if (raw !== undefined && raw !== null && raw !== '') {
    if (!/^\d+$/.test(String(raw))) {
      return jsonResponse(400, {
        error: 'invalid_ms',
        message: 'ms must be an integer between 0 and 5000',
      });
    }
    delayMs = Number(raw);
    if (!Number.isInteger(delayMs) || delayMs < 0 || delayMs > MAX_DELAY_MS) {
      return jsonResponse(400, {
        error: 'invalid_ms',
        message: 'ms must be an integer between 0 and 5000',
      });
    }
  }
  await sleep(delayMs);
  return jsonResponse(200, { ok: true, waitedMs: delayMs });
}
