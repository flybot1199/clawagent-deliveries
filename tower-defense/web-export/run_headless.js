#!/usr/bin/env node
/* run_headless.js — headless runner for the isomorphic HTML5 build.
 * Executes a deterministic session and writes trajectory events as JSON Lines.
 *
 * Example:
 *   node tower-defense/web-export/run_headless.js \
 *     --plan run-001 --out trajectory/events.jsonl --summary-out /tmp/summary.json
 */
'use strict';

const fs = require('fs');
const path = require('path');
const Engine = require('./engine.js');

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (token.startsWith('--')) {
      const key = token.slice(2);
      const next = argv[i + 1];
      if (next === undefined || next.startsWith('--')) {
        args[key] = true;
      } else {
        args[key] = next;
        i += 1;
      }
    }
  }
  return args;
}

function loadVersionSha(projectDir) {
  const versionPath = path.join(projectDir, 'version.json');
  if (fs.existsSync(versionPath)) {
    return JSON.parse(fs.readFileSync(versionPath, 'utf8')).version_sha;
  }
  return '000000000000';
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const projectDir = path.join(__dirname, '..');
  const configPath = args.config ? path.resolve(args.config) : path.join(projectDir, 'config', 'game_config.json');
  const config = JSON.parse(fs.readFileSync(configPath, 'utf8'));
  const planPath = args['plan-file'] ? path.resolve(args['plan-file']) : path.join(projectDir, 'config', 'input_plan.json');
  let plan = { actions: [] };
  let planName = null;
  let planScene = null;
  let planSeed = null;

  if (!args['no-plan'] && args.plan !== 'none' && fs.existsSync(planPath)) {
    const planDoc = JSON.parse(fs.readFileSync(planPath, 'utf8'));
    planName = args.plan || 'run-001';
    if (planDoc.plans && planDoc.plans[planName]) {
      const entry = planDoc.plans[planName];
      plan = { actions: (entry.actions || []).slice() };
      planScene = entry.scene || null;
      planSeed = entry.seed !== undefined ? entry.seed : null;
    } else if (args.plan) {
      throw new Error('Unknown plan: ' + args.plan);
    }
  }

  let sceneName = args.scene || planScene || config.default_scene;
  let seed = args.seed !== undefined ? parseInt(args.seed, 10) : (planSeed !== null ? planSeed : config.seed_default);

  if (args['quit-frame'] !== undefined) {
    plan.actions.push({ frame: parseInt(args['quit-frame'], 10), action: 'quit' });
  }

  const versionSha = args['version-sha'] || loadVersionSha(projectDir);
  const session = new Engine.Session({
    config: config,
    sceneName: sceneName,
    seed: seed,
    versionSha: versionSha,
    inputPlan: plan,
    env: process.env
  });
  session.RunSession(seed);
  const maxFrames = args['max-frames'] !== undefined ? parseInt(args['max-frames'], 10) : undefined;
  session.RunToEnd(maxFrames);
  const jsonLines = session.recorder.ToJsonLines();
  const summary = session.Summary();
  summary.plan = planName;

  if (args.out && args.out !== true) {
    fs.writeFileSync(path.resolve(args.out), jsonLines, 'utf8');
  } else if (!args['summary-only']) {
    process.stdout.write(jsonLines);
  }
  const summaryText = JSON.stringify(summary);
  if (args['summary-out'] && args['summary-out'] !== true) {
    fs.writeFileSync(path.resolve(args['summary-out']), summaryText + '\n', 'utf8');
  } else {
    process.stderr.write(summaryText + '\n');
  }
}

main();
