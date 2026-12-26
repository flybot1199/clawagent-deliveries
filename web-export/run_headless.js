#!/usr/bin/env node
/**
 * 《岛建日志》——**无头**跑一遍场景，打印汇总 JSON。
 *
 * # 用法
 *
 * ```bash
 * node web-export/run_headless.js --scene scene-harbor-build
 * ```
 *
 * # 干什么用的
 *
 * `tests/test_acceptance.py` 拿它的输出**与 Python 端的汇总逐字段比对**
 * ⇒ ⇒ 「浏览器兜底与 Python 核心是同一套行为」这句话是**被测出来的**，
 * 不是写在文档里就算数。
 *
 * # 输出
 *
 * 一行 JSON：`{"scene":…, "frames":…, "placed":…, "energy":…, "errors":…,
 * "goal":…, "status":…, "digest":…}`（字段与 Python 端同名）。
 */

'use strict';

const fs = require('fs');
const path = require('path');
const engine = require('./engine.js');

const HERE = __dirname;
const ROOT = path.resolve(HERE, '..');

function parseArgs(argv) {
  const out = { scene: null, records: false };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--scene' && i + 1 < argv.length) { out.scene = argv[i + 1]; i++; }
    else if (argv[i] === '--records') { out.records = true; }
  }
  return out;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const config = engine.loadConfig(require(path.join(HERE, 'config.js')));
  const scenes = JSON.parse(fs.readFileSync(path.join(ROOT, 'island-builder', 'scenes.json'), 'utf8'));
  const sceneName = args.scene || scenes.scenes[0].name;
  const session = engine.RunSession(null, sceneName, config, scenes);
  const records = engine.runFrames(session);
  const summary = session.summary();
  if (args.records) {
    for (const rec of records) console.log(JSON.stringify(rec));
  } else {
    console.log(JSON.stringify(summary));
  }
}

main();
