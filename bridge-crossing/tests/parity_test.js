/*
 * Node parity harness: replays the committed trajectory through the browser
 * game core (web/game.js) and compares every frame with events.jsonl.
 *
 * Usage: node bridge-crossing/tests/parity_test.js [repo_root]
 * Output: one JSON line on stdout; exit 0 when every frame matches.
 */
'use strict';

const fs = require('fs');
const path = require('path');

const repoRoot = path.resolve(process.argv[2] || path.join(__dirname, '..', '..'));

function loadWebConfig() {
  const text = fs.readFileSync(path.join(repoRoot, 'bridge-crossing', 'web', 'config.js'), 'utf8');
  const sandbox = {};
  new Function('window', text)(sandbox);
  return sandbox.BRIDGE_DATA;
}

function approxEqual(a, b) {
  if (typeof a === 'number' && typeof b === 'number') return Math.abs(a - b) <= 1e-6;
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((value, index) => approxEqual(value, b[index]));
  }
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    const keysA = Object.keys(a).sort();
    const keysB = Object.keys(b).sort();
    return keysA.length === keysB.length && keysA.every((key, index) => keysA[index] === keysB[index] && approxEqual(a[key], b[key]));
  }
  return a === b;
}

const COMPARE_KEYS = [
  'frame', 't_ms', 'fps', 'scene', 'seed', 'elapsed_ms', 'remaining_ms', 'input',
  'visible_action', 'result_state', 'frozen', 'slot', 'penalty_ms', 'bridge',
  'gap_need', 'options', 'character_x',
];

function main() {
  const data = loadWebConfig();
  const { BridgeGame } = require(path.join(repoRoot, 'bridge-crossing', 'web', 'game.js'));
  const planksData = {
    planks: data.planks,
    gap_requirements: data.gap_requirements,
    assets: data.assets,
  };

  function replayRun(relPath) {
    const events = fs
      .readFileSync(path.join(repoRoot, relPath), 'utf8')
      .trim()
      .split('\n')
      .map((line) => JSON.parse(line));
    const game = new BridgeGame(data.config, planksData, events[0].seed);
    let snapshot = game.snapshot([], false);
    const mismatches = [];
    function compare(frameIndex, recorded, actual) {
      for (const key of COMPARE_KEYS) {
        if (!approxEqual(recorded[key], actual[key])) {
          mismatches.push({ frame: frameIndex, key, recorded: recorded[key], actual: actual[key] });
        }
      }
    }
    compare(0, events[0], snapshot);
    for (let i = 1; i < events.length; i += 1) {
      snapshot = game.onFrame(events[i].input);
      compare(i, events[i], snapshot);
    }
    return {
      frames: events.length,
      terminal: {
        frame: snapshot.frame,
        result_state: snapshot.result_state,
        elapsed_ms: snapshot.elapsed_ms,
      },
      mismatch_count: mismatches.length,
      mismatches: mismatches.slice(0, 10),
    };
  }

  function planOf(seed) {
    const game = new BridgeGame(data.config, planksData, seed);
    return {
      seed,
      gap_types: game.plan.gapTypes,
      initial_orders: game.plan.initialOrders,
      tide_period_frames: game.plan.tidePeriodFrames,
    };
  }

  const result = {
    ok: true,
    runs: {
      'run-001': replayRun('trajectory/events.jsonl'),
      'run-002-timeout': replayRun('trajectory/events-timeout.jsonl'),
    },
    plans: {
      main: planOf(data.config.seed),
      smoke: planOf(1),
    },
  };
  result.ok = Object.values(result.runs).every((run) => run.mismatch_count === 0);
  process.stdout.write(JSON.stringify(result) + '\n');
  process.exit(result.ok ? 0 : 1);
}

main();
