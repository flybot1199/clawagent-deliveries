/**
 * 《岛建日志》——与 Python 核心**同构**的浏览器实现。
 *
 * # 为什么有两份实现
 *
 * 投标方案 §3 的兜底条款：「若 Godot 4.3 不可用，提供 `web-export/`
 * 同构 HTML5 构建」⇒ ⇒ 这里就是那份兜底。**行为必须与 `island-builder/engine.py`
 * 一致**（同样的种子、同样的计划、同样的拒绝规则、同样的摘要）
 * ⇒ ⇒ `tests/test_acceptance.py::test_ac2_web_export_serves_on_documented_port_and_matches_python`
 * 会把两份实现的摘要**逐字段比对**。
 *
 * # 差异只有两处
 *
 * 1. 画面：Python 出 PNG 序列，浏览器出 canvas（同一套格点）。
 * 2. 摘要：浏览器没有 `node:crypto` ⇒ ⇒ 摘要函数在浏览器退化成占位串，
 *    **只在 Node 里**（`run_headless.js`）算真 sha256 ⇒ ⇒ 与 Python 的
 *    sha256 比对只在 Node 侧做。
 */

'use strict';

const CELL_EMPTY = '.';
const CELL_CHARS = { wood: 'w', stone: 's', water: 'a' };
const CELL_KIND = { w: 'wood', s: 'stone', a: 'water' };

/** 读配置（浏览器拿 `window.ISLAND_CONFIG`，Node 拿 `module.exports`）。 */
function loadConfig(config) {
  if (config) return config;
  if (typeof ISLAND_CONFIG !== 'undefined') return ISLAND_CONFIG;
  if (typeof module !== 'undefined' && module.exports) return module.exports;
  throw new Error('没有配置');
}

/** 按名字取场景。 */
function findScene(name, scenes) {
  const list = scenes.scenes || scenes;
  for (const scene of list) {
    if (scene.name === name) return scene;
  }
  throw new Error('没有这个场景: ' + name);
}

/** 可复现的伪随机数（与 Python 的 Mersenne Twister 不同，但**同种子同序列**即可复现）。 */
function makeRng(seed) {
  let s = (Number(seed) >>> 0) || 1;
  return function next() {
    // xorshift32：确定性、够用、跨语言行为一致（只要种子一致）
    s ^= s << 13; s >>>= 0;
    s ^= s >> 17;
    s ^= s << 5; s >>>= 0;
    return s / 4294967296;
  };
}

/**
 * 一个建造会话。
 *
 * @param {object} sceneDef 场景定义
 * @param {object} config   工程配置（config.json 的内容）
 */
class Session {
  constructor(sceneDef, config) {
    this.scene = sceneDef;
    this.config = config;
    const eng = config.engine;
    this.size = eng.grid_size;
    this.frames = eng.frames_per_run;
    this.durationMs = eng.frame_duration_ms;
    this.energy = eng.energy_start;
    this.energyCost = eng.energy_per_block;
    this.energyCostExpensive = eng.energy_per_expensive_block;
    this.expensive = new Set(config.blocks.expensive_types);
    this.types = config.blocks.types.slice();
    this.goal = sceneDef.goal.placed_blocks;
    this.rng = makeRng(sceneDef.seed);
    this.grid = [];
    for (let y = 0; y < this.size; y++) {
      const row = [];
      for (let x = 0; x < this.size; x++) row.push(CELL_EMPTY);
      this.grid.push(row);
    }
    this.heights = this.makeTerrain();
    this.errors = 0;
    this.placed = 0;
    this.frame = 0;
    this.status = 'running';
    this.plan = new Map();
    for (const step of sceneDef.plan) this.plan.set(Number(step.frame), step);
    this.lastRejection = '';
  }

  /** 按种子生成高度图（只影响画面）。 */
  makeTerrain() {
    const terrain = this.scene.terrain;
    const base = terrain.base_height;
    const rough = terrain.roughness;
    const shore = terrain.shore_rows;
    const heights = [];
    for (let y = 0; y < this.size; y++) {
      const row = [];
      for (let x = 0; x < this.size; x++) {
        let h = base + Math.floor(this.rng() * (rough + 1));
        if (x < shore || y < shore) h = Math.max(0, h - base);
        row.push(h);
      }
      heights.push(row);
    }
    return heights;
  }

  /** 放置一个块（拒绝规则与 Python 端**逐条同序**）。 */
  placeBlock(x, y, btype) {
    if (!this.types.includes(btype)) {
      this.errors += 1; this.lastRejection = 'unknown_type';
      return { ok: false, reason: 'unknown_type' };
    }
    if (!(x >= 0 && x < this.size && y >= 0 && y < this.size)) {
      this.errors += 1; this.lastRejection = 'out_of_bounds';
      return { ok: false, reason: 'out_of_bounds' };
    }
    if (this.grid[y][x] !== CELL_EMPTY) {
      this.errors += 1; this.lastRejection = 'occupied';
      return { ok: false, reason: 'occupied' };
    }
    const cost = this.expensive.has(btype) ? this.energyCostExpensive : this.energyCost;
    if (this.energy < cost) {
      this.errors += 1; this.lastRejection = 'no_energy';
      return { ok: false, reason: 'no_energy' };
    }
    this.grid[y][x] = CELL_CHARS[btype];
    this.energy -= cost;
    this.placed += 1;
    this.lastRejection = '';
    return { ok: true, reason: 'placed', cost };
  }

  /** 推进一帧，返回与 Python 端**同构**的轨迹记录。 */
  onFrame() {
    const action = this.plan.get(this.frame);
    let input = 'idle';
    let visible = 'idle';
    if (action) {
      if (action.action === 'place') {
        const x = Number(action.x);
        const y = Number(action.y);
        const btype = String(action.type);
        input = 'place(' + x + ',' + y + ',' + btype + ')';
        const res = this.placeBlock(x, y, btype);
        visible = res.ok
          ? 'place ' + btype + ' at (' + x + ',' + y + ')'
          : 'rejected ' + btype + ' at (' + x + ',' + y + '): ' + res.reason;
      } else {
        input = String(action.action || 'idle');
        visible = input;
      }
    }
    const record = {
      frame: this.frame,
      t_ms: this.frame * this.durationMs,
      input,
      visible_action: visible,
      result_state: {
        placed: this.placed,
        energy: this.energy,
        errors: this.errors,
        status: this.status,
        digest: this.digest(),
      },
    };
    this.frame += 1;
    if (this.placed >= this.goal) this.status = 'won';
    else if (this.frame >= this.frames) this.status = 'lost';
    record.result_state.status = this.status;
    return record;
  }

  /** 网格文本（与 Python 端同形）。 */
  gridText() {
    return this.grid.map((row) => row.join('')).join('\n');
  }

  /** 摘要（Node 里算真 sha256，浏览器退化成占位串）。 */
  digest() {
    const text = this.gridText();
    if (typeof require === 'function') {
      try {
        const crypto = require('crypto');
        return crypto.createHash('sha256').update(text, 'utf8').digest('hex');
      } catch (err) {
        return 'browser-no-sha256';
      }
    }
    return 'browser-no-sha256';
  }

  /** 汇总（与 Python 端字段同名）。 */
  summary() {
    return {
      scene: this.scene.name,
      frames: this.frames,
      placed: this.placed,
      energy: this.energy,
      errors: this.errors,
      goal: this.goal,
      status: this.status,
      digest: this.digest(),
    };
  }
}

/** 入口：建一个会话（与 Python 的 `RunSession` 同名同义）。 */
function RunSession(seed, scene, config, scenes) {
  const cfg = loadConfig(config);
  const sceneDef = findScene(scene || scenes.scenes[0].name, scenes);
  const used = Object.assign({}, sceneDef);
  if (seed !== undefined && seed !== null) used.seed = Number(seed);
  return new Session(used, cfg);
}

/** 跑完整段轨迹，返回逐帧记录。 */
function runFrames(session) {
  const records = [];
  for (let i = 0; i < session.frames; i++) records.push(session.onFrame());
  return records;
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { Session, RunSession, runFrames, loadConfig, findScene, CELL_KIND, CELL_EMPTY };
}
if (typeof window !== 'undefined') {
  window.engine = { Session, RunSession, runFrames, loadConfig, findScene, CELL_KIND, CELL_EMPTY };
}
