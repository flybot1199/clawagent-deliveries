#!/usr/bin/env node
/* Replay a trajectory session through the HTML5/Node game core and compare it
 * with the committed JSONL trace.  Usage:
 *   node scripts/verify_trajectory.js [run-001]
 */
'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.dirname(__dirname);
const DSG = require(path.join(ROOT, 'deepspace-guard', 'web-export', 'game.js'));

function readJson(file) {
  return JSON.parse(fs.readFileSync(file, 'utf8'));
}

function numClose(a, b, tol) {
  return Math.abs(a - b) <= tol;
}

function compare(committed, replayed, tol) {
  const problems = [];
  if (committed.length !== replayed.length) {
    problems.push(`frame count committed=${committed.length} replayed=${replayed.length}`);
    return problems;
  }
  for (let i = 0; i < committed.length; i++) {
    const a = committed[i];
    const b = replayed[i];
    const tag = `frame ${a.frame}`;
    if (a.frame !== b.frame) problems.push(`${tag}: frame mismatch`);
    if (a.ts_ms !== b.ts_ms) problems.push(`${tag}: ts_ms ${a.ts_ms} != ${b.ts_ms}`);
    if (a.scene_name !== b.scene_name) problems.push(`${tag}: scene_name ${a.scene_name} != ${b.scene_name}`);
    if (a.result_state !== b.result_state) problems.push(`${tag}: result_state ${a.result_state} != ${b.result_state}`);
    if (a.result_reason !== b.result_reason) problems.push(`${tag}: result_reason ${a.result_reason} != ${b.result_reason}`);
    if (a.expected !== b.expected) problems.push(`${tag}: expected ${a.expected} != ${b.expected}`);
    if (a.input.type !== b.input.type) problems.push(`${tag}: input.type ${a.input.type} != ${b.input.type}`);
    if (!numClose(a.input.x, b.input.x, tol) || !numClose(a.input.y, b.input.y, tol)) {
      problems.push(`${tag}: input xy mismatch ${JSON.stringify(a.input)} vs ${JSON.stringify(b.input)}`);
    }
    const va = a.visible_action;
    const vb = b.visible_action;
    if (va.scene !== vb.scene || va.wave !== vb.wave || va.hp !== vb.hp || va.score !== vb.score) {
      problems.push(`${tag}: visible_action state mismatch`);
    }
    if (!numClose(va.player.x, vb.player.x, tol) || !numClose(va.player.y, vb.player.y, tol)) {
      problems.push(`${tag}: player mismatch ${JSON.stringify(va.player)} vs ${JSON.stringify(vb.player)}`);
    }
    if (va.bullets.length !== vb.bullets.length) {
      problems.push(`${tag}: bullet count ${va.bullets.length} != ${vb.bullets.length}`);
    } else {
      for (let j = 0; j < va.bullets.length; j++) {
        const x = va.bullets[j];
        const y = vb.bullets[j];
        if (x.id !== y.id || x.kind !== y.kind || !numClose(x.x, y.x, tol) || !numClose(x.y, y.y, tol)) {
          problems.push(`${tag}: bullet ${j} mismatch ${JSON.stringify(x)} vs ${JSON.stringify(y)}`);
          break;
        }
      }
    }
    if (problems.length > 5) break;
  }
  return problems;
}

function main() {
  const runId = process.argv[2] || 'run-001';
  const cfg = readJson(path.join(ROOT, 'deepspace-guard', 'config', 'game_config.json'));
  const session = readJson(path.join(ROOT, 'deepspace-guard', 'trajectory', 'sessions', `${runId}.session.json`));
  const committed = fs
    .readFileSync(path.join(ROOT, 'deepspace-guard', 'trajectory', `${runId}.jsonl`), 'utf8')
    .trimEnd()
    .split('\n')
    .map((line) => JSON.parse(line));
  const replayed = DSG.runSession(cfg, session);
  const tol = 0.01;
  const problems = compare(committed, replayed, tol);
  const last = replayed[replayed.length - 1];
  const mismatchFrames = replayed.filter((r) => r.result_state !== r.expected).length;
  const summary = {
    run_id: runId,
    frames_committed: committed.length,
    frames_replayed: replayed.length,
    final_scene: last.scene_name,
    final_result_state: last.result_state,
    error_rate: mismatchFrames / replayed.length,
    tolerance: tol,
    problems: problems.length,
    ok: problems.length === 0
  };
  console.log(JSON.stringify(summary));
  if (problems.length) {
    console.error(problems.join('\n'));
    process.exit(1);
  }
}

main();
