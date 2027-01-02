#!/usr/bin/env node
import { startStack } from './stack.mjs';

function parseArgs(argv) {
  const args = { workspace: null, port: 8081, apiPort: 3001 };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--workspace') args.workspace = argv[++i];
    else if (arg === '--port') args.port = Number(argv[++i]);
    else if (arg === '--api-port') args.apiPort = Number(argv[++i]);
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.workspace) {
    throw new Error('--workspace is required');
  }
  const stack = await startStack({
    workspace: args.workspace,
    webPort: args.port,
    apiPort: args.apiPort,
  });
  console.log(`READY ${stack.baseUrl}`);
  let stopping = false;
  const shutdown = async () => {
    if (stopping) return;
    stopping = true;
    await stack.stop();
    process.exit(0);
  };
  process.on('SIGTERM', shutdown);
  process.on('SIGINT', shutdown);
  setInterval(() => {}, 1 << 30);
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(2);
});
