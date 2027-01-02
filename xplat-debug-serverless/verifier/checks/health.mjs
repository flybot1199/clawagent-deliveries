#!/usr/bin/env node
import { startStack } from '../lib/stack.mjs';
import { createReporter } from '../lib/report.mjs';

function parseArgs(argv) {
  const args = { workspace: null, port: 8081, apiPort: 3001, runs: 5 };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--workspace') args.workspace = argv[++i];
    else if (arg === '--port') args.port = Number(argv[++i]);
    else if (arg === '--api-port') args.apiPort = Number(argv[++i]);
    else if (arg === '--runs') args.runs = Number(argv[++i]);
  }
  return args;
}

export async function test_cold_start_health_ok(baseUrl) {
  const response = await fetch(`${baseUrl}/api/health`);
  if (response.status !== 200) {
    return { ok: false, detail: `status=${response.status}` };
  }
  const body = await response.json();
  const ok = body.status === 'ok' && body.service === 'xplat-catalog-api' && body.items === 6;
  return { ok, detail: `status=200 body=${JSON.stringify(body)}` };
}

export async function test_cold_start_index_ok(baseUrl) {
  const response = await fetch(`${baseUrl}/`);
  const text = await response.text();
  const contentType = response.headers.get('content-type') || '';
  const ok = response.status === 200
    && contentType.includes('text/html')
    && text.includes('Serverless 函数服务目录')
    && text.includes('/app.js');
  return { ok, detail: `status=${response.status} content_type=${contentType}` };
}

export async function test_cold_start_items_seed_ok(baseUrl) {
  const response = await fetch(`${baseUrl}/api/items`);
  if (response.status !== 200) {
    return { ok: false, detail: `status=${response.status}` };
  }
  const body = await response.json();
  const ids = Array.isArray(body.items) ? body.items.map((item) => item.id) : [];
  const ok = body.total === 6
    && ids.length === 6
    && new Set(ids).size === 6
    && body.seedVersion === 'seed-v1';
  return { ok, detail: `total=${body.total} unique_ids=${new Set(ids).size} seed=${body.seedVersion}` };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const reporter = createReporter('health');
  if (!args.workspace) {
    throw new Error('--workspace is required');
  }

  for (let run = 1; run <= args.runs; run += 1) {
    let stack;
    try {
      stack = await startStack({
        workspace: args.workspace,
        webPort: args.port,
        apiPort: args.apiPort,
      });
    } catch (error) {
      reporter.check(false, `health.cold${run}.boot`, `error=${error.message.split('\n')[0]}`);
      continue;
    }
    const baseUrl = stack.baseUrl;
    const timing = `run=${run} api_ready_ms=${stack.timings.apiReadyMs} web_ready_ms=${stack.timings.webReadyMs}`;
    console.log(`COLD_START ${timing}`);

    try {
      const health = await test_cold_start_health_ok(baseUrl);
      reporter.check(health.ok, `health.cold${run}.api_health`, health.detail);

      const index = await test_cold_start_index_ok(baseUrl);
      reporter.check(index.ok, `health.cold${run}.static_index`, index.detail);

      const items = await test_cold_start_items_seed_ok(baseUrl);
      reporter.check(items.ok, `health.cold${run}.items_seed`, items.detail);
    } catch (error) {
      reporter.check(false, `health.cold${run}.exception`, `error=${error.message}`);
    } finally {
      await stack.stop();
    }
  }

  const failed = reporter.summary();
  process.exitCode = failed > 0 ? 1 : 0;
}

const invokedDirectly = process.argv[1]
  && import.meta.url === new URL(`file://${process.argv[1]}`).href;

if (invokedDirectly) {
  main().catch((error) => {
    console.error(error.stack || error.message);
    process.exit(2);
  });
}
