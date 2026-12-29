#!/usr/bin/env node
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createReporter } from '../lib/report.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DEFAULT_REPO_ROOT = path.resolve(HERE, '..', '..');

function parseArgs(argv) {
  const args = { repoRoot: DEFAULT_REPO_ROOT };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--repo-root') {
      args.repoRoot = path.resolve(argv[++i]);
    }
  }
  return args;
}

function isNonEmptyFile(filePath) {
  return existsSync(filePath) && statSync(filePath).isFile() && statSync(filePath).size > 0;
}

export function test_task_statement_present(repoRoot) {
  const taskPath = path.join(repoRoot, 'task.md');
  if (!isNonEmptyFile(taskPath)) {
    return { ok: false, detail: 'task.md missing' };
  }
  const text = readFileSync(taskPath, 'utf8');
  const required = ['viewport', '菜单', 'clipboard', '/api/health', '/api/items', '/api/slow', '375'];
  const missing = required.filter((token) => !text.includes(token));
  const ok = missing.length === 0;
  return { ok, detail: `bytes=${text.length} missing=${missing.length ? missing.join(',') : 'none'}` };
}

export function test_workspace_present(repoRoot) {
  const workspace = path.join(repoRoot, 'workspace');
  const required = [
    'dev-server.mjs',
    'serverless.yml',
    'package.json',
    'functions/health.mjs',
    'functions/items.mjs',
    'functions/slow.mjs',
    'app/index.html',
    'app/styles.css',
    'app/app.js',
    'data/items.json',
    'nginx/nginx.conf.template',
    'scripts/start.sh',
  ];
  const missing = required.filter((rel) => !isNonEmptyFile(path.join(workspace, rel)));
  let seedCount = -1;
  try {
    const items = JSON.parse(readFileSync(path.join(workspace, 'data/items.json'), 'utf8'));
    seedCount = Array.isArray(items) ? items.length : -1;
  } catch (error) {
    seedCount = -1;
  }
  const ok = missing.length === 0 && seedCount === 6;
  return { ok, detail: `files=${required.length - missing.length}/${required.length} seed_items=${seedCount}` };
}

export function test_reference_solution_present(repoRoot) {
  const refDir = path.join(repoRoot, 'reference-solution');
  const patches = ['css.patch', 'menu.patch', 'clipboard.patch'];
  const missing = patches.filter((name) => !isNonEmptyFile(path.join(refDir, name)));
  const ok = missing.length === 0;
  return { ok, detail: `patches=${patches.length - missing.length}/${patches.length}` };
}

export function test_verifier_present(repoRoot) {
  const verifier = path.join(repoRoot, 'verifier');
  const checks = [
    'run.sh',
    'README.md',
    'checks/health.mjs',
    'checks/functional.mjs',
    'checks/recovery.sh',
    'checks/regression.sh',
    'checks/complete.mjs',
    'checks/offline.mjs',
    'checks/reference.sh',
    'lib/stack.mjs',
  ];
  const missing = checks.filter((rel) => !isNonEmptyFile(path.join(verifier, rel)));
  let bypassCount = 0;
  let correctCount = 0;
  try {
    bypassCount = readdirSync(path.join(verifier, 'fixtures', 'bypass'))
      .filter((name) => name.endsWith('.patch') && !name.startsWith('._')).length;
    correctCount = readdirSync(path.join(verifier, 'fixtures', 'correct'))
      .filter((name) => name.endsWith('.patch') && !name.startsWith('._')).length;
  } catch (error) {
    bypassCount = 0;
  }
  const ok = missing.length === 0 && bypassCount === 8 && correctCount >= 1;
  return {
    ok,
    detail: `files=${checks.length - missing.length}/${checks.length} bypass_fixtures=${bypassCount} correct_fixtures=${correctCount}`,
  };
}

export function test_verifier_checks_are_black_box(repoRoot) {
  const verifier = path.join(repoRoot, 'verifier');
  const blackBoxFiles = [
    'checks/health.mjs',
    'checks/functional.mjs',
    'checks/offline.mjs',
    'checks/recovery.sh',
    'lib/stack.mjs',
  ];
  const offenders = [];
  for (const rel of blackBoxFiles) {
    const text = readFileSync(path.join(verifier, rel), 'utf8');
    if (text.includes('reference-solution')) offenders.push(rel);
  }
  const ok = offenders.length === 0;
  return { ok, detail: `scanned=${blackBoxFiles.length} offenders=${offenders.length ? offenders.join(',') : 'none'}` };
}

export function test_sources_licenses_complete(repoRoot) {
  const sourcePath = path.join(repoRoot, 'SOURCES-LICENSES.md');
  if (!isNonEmptyFile(sourcePath)) {
    return { ok: false, detail: 'SOURCES-LICENSES.md missing' };
  }
  const lines = readFileSync(sourcePath, 'utf8').split('\n');
  const rows = lines
    .map((line) => line.trim())
    .filter((line) => line.startsWith('|') && line.endsWith('|'))
    .map((line) => line.slice(1, -1).split('|').map((cell) => cell.trim()))
    .filter((cells) => cells.length >= 5 && !/^-+$/.test(cells[0].replace(/[:\s]/g, '')) && cells[0] !== '依赖');
  const valid = rows.filter((cells) => cells.slice(0, 5).every(Boolean) && /^https?:\/\//.test(cells[3]));
  const ok = rows.length >= 6 && valid.length === rows.length;
  return {
    ok,
    detail: `packages=${rows.length} with_license_url=${valid.length}`,
  };
}

export function test_no_hardcoded_runtime_config(repoRoot) {
  const workspace = path.join(repoRoot, 'workspace');
  const verifier = path.join(repoRoot, 'verifier');
  const devServer = readFileSync(path.join(workspace, 'dev-server.mjs'), 'utf8');
  const appJs = readFileSync(path.join(workspace, 'app/app.js'), 'utf8');
  const nginxTemplate = readFileSync(path.join(workspace, 'nginx/nginx.conf.template'), 'utf8');
  const recoverySh = readFileSync(path.join(verifier, 'checks/recovery.sh'), 'utf8');
  const stackMjs = readFileSync(path.join(verifier, 'lib/stack.mjs'), 'utf8');
  const hits = [];

  if (!devServer.includes('process.env.PORT') || /listen\(\s*3001/.test(devServer)) {
    hits.push('dev-server.mjs:port_not_from_env');
  }
  if (/localhost|127\.0\.0\.1|:3001|:8081/.test(appJs)) {
    hits.push('app.js:hardcoded_origin');
  }
  if (!['__WEB_PORT__', '__API_PORT__', '__RUN_DIR__', '__APP_ROOT__'].every((token) => nginxTemplate.includes(token))
      || /listen\s+127\.0\.0\.1:[0-9]+/.test(nginxTemplate)) {
    hits.push('nginx.template:hardcoded_port');
  }
  if (!recoverySh.includes('--threshold') || !recoverySh.includes('THRESHOLD_MS')) {
    hits.push('recovery.sh:threshold_not_configurable');
  }
  if (!stackMjs.includes('webPort') || !stackMjs.includes('apiPort')) {
    hits.push('stack.mjs:ports_not_parameterized');
  }
  const ok = hits.length === 0;
  return {
    ok,
    detail: `carriers=env+cli+template scanned=5 hits=${hits.length ? hits.join(',') : 'none'}`,
  };
}

export function runPackagingChecks(repoRoot) {
  const reporter = createReporter('packaging');
  const checks = [
    ['packaging.task_statement_present', test_task_statement_present],
    ['packaging.workspace_present', test_workspace_present],
    ['packaging.reference_solution_present', test_reference_solution_present],
    ['packaging.verifier_present', test_verifier_present],
    ['packaging.verifier_checks_are_black_box', test_verifier_checks_are_black_box],
    ['packaging.sources_licenses_complete', test_sources_licenses_complete],
    ['packaging.no_hardcoded_runtime_config', test_no_hardcoded_runtime_config],
  ];
  for (const [id, fn] of checks) {
    try {
      const result = fn(repoRoot);
      reporter.check(result.ok, id, result.detail);
    } catch (error) {
      reporter.check(false, id, `error=${error.message}`);
    }
  }
  return reporter.summary();
}

const invokedDirectly = process.argv[1]
  && import.meta.url === new URL(`file://${process.argv[1]}`).href;

if (invokedDirectly) {
  const args = parseArgs(process.argv.slice(2));
  const failed = runPackagingChecks(args.repoRoot);
  process.exitCode = failed > 0 ? 1 : 0;
}
