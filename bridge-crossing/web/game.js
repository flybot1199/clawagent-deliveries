/*
 * 渡桥（限时渡桥 · 困难）—— 浏览器可玩版本。
 *
 * 规则核心与 Python 引擎逐位一致（SplitMix64 + 相同帧循环），
 * 由 tests/test_web_parity.py 通过 Node 对拍验证。
 * 仅依赖浏览器内置 Canvas 2D / Audio / requestAnimationFrame。
 */
(function (root) {
  'use strict';

  const MASK64 = (1n << 64n) - 1n;
  const TIDE_SEED_SALT = 0x5DEECE66Dn;

  class SplitMix64 {
    constructor(seed) {
      this.state = BigInt(seed) & MASK64;
    }
    nextU64() {
      this.state = (this.state + 0x9E3779B97F4A7C15n) & MASK64;
      let z = this.state;
      z = ((z ^ (z >> 30n)) * 0xBF58476D1CE4E5B9n) & MASK64;
      z = ((z ^ (z >> 27n)) * 0x94D049BB133111EBn) & MASK64;
      return z ^ (z >> 31n);
    }
    randbelow(n) {
      return Number(this.nextU64() % BigInt(n));
    }
    shuffle(items) {
      for (let i = items.length - 1; i > 0; i -= 1) {
        const j = this.randbelow(i + 1);
        const tmp = items[i];
        items[i] = items[j];
        items[j] = tmp;
      }
    }
  }

  function round3(value) {
    return Math.round(value * 1000) / 1000;
  }

  function baseMs(frame, fps) {
    return (frame * 1000) / fps;
  }

  function buildPlan(cfg, plankCount, seed) {
    const rng = new SplitMix64(seed);
    const base = [];
    for (let i = 0; i < plankCount; i += 1) base.push(i);
    rng.shuffle(base);
    const gapTypes = base.slice(0, cfg.gap_count);
    while (gapTypes.length < cfg.gap_count) gapTypes.push(rng.randbelow(plankCount));
    const initialOrders = [];
    for (let g = 0; g < cfg.gap_count; g += 1) {
      const order = [];
      for (let i = 0; i < plankCount; i += 1) order.push(i);
      rng.shuffle(order);
      initialOrders.push(order);
    }
    const tidePeriodFrames = Math.max(1, Math.round((cfg.tide_period_ms * cfg.fps) / 1000));
    const tideSeed = (BigInt(seed) ^ TIDE_SEED_SALT) & MASK64;
    return { seed, gapTypes, initialOrders, tidePeriodFrames, tideSeed };
  }

  class BridgeGame {
    constructor(cfg, planksData, seed) {
      this.cfg = cfg;
      this.planksData = planksData;
      this.seed = seed === undefined || seed === null ? cfg.seed : seed;
      this.plan = buildPlan(cfg, planksData.planks.length, this.seed);
      this.slot = 0;
      this.bridge = new Array(cfg.gap_count).fill(null);
      this.orders = this.plan.initialOrders.map((order) => order.slice());
      this.available = this.plan.initialOrders.map(() => new Array(cfg.plank_options).fill(true));
      this.phase = 'select';
      this.walkEndMs = 0;
      this.penaltyMs = 0;
      this.frame = 0;
      this.elapsedMs = 0;
      this.lastAction = { type: 'level_start', frame: 0 };
      this.tideRng = new SplitMix64(this.plan.tideSeed);
      this.tideCount = 0;
    }

    get resultState() {
      return (this.phase === 'win' || this.phase === 'fail') ? this.phase : 'playing';
    }

    plankKey(plankId) {
      return this.planksData.planks[plankId].key;
    }

    plankName(plankId) {
      return this.planksData.planks[plankId].name;
    }

    gapRequirement() {
      const safeSlot = Math.min(this.slot, this.cfg.gap_count - 1);
      const key = this.plankKey(this.plan.gapTypes[safeSlot]);
      const req = Object.assign({}, this.planksData.gap_requirements[key]);
      req.required = key;
      return req;
    }

    validDisplayIndex() {
      if (this.phase !== 'select') return null;
      const gap = this.slot;
      const required = this.plan.gapTypes[gap];
      for (let i = 0; i < this.orders[gap].length; i += 1) {
        if (this.available[gap][i] && this.orders[gap][i] === required) return i;
      }
      return null;
    }

    pickPlank(n) {
      const cfg = this.cfg;
      if (typeof n !== 'number' || !Number.isInteger(n)) {
        this.lastAction = { type: 'pick_invalid', index: String(n), reason: 'not_an_int', frame: this.frame };
        return false;
      }
      if (this.phase === 'win' || this.phase === 'fail') {
        this.lastAction = { type: 'input_frozen', attempted: ['pick:' + n], frame: this.frame };
        return false;
      }
      if (n < 0 || n >= cfg.plank_options) {
        if (this.phase === 'select') {
          this.penaltyMs += cfg.invalid_pick_penalty_ms;
          this.lastAction = {
            type: 'pick_invalid', index: n, reason: 'out_of_range', gap: this.slot,
            penalty_ms: cfg.invalid_pick_penalty_ms, frame: this.frame,
          };
        } else {
          this.lastAction = { type: 'pick_blocked', index: n, reason: 'walking', frame: this.frame };
        }
        return false;
      }
      if (this.phase === 'walking') {
        this.lastAction = { type: 'pick_blocked', index: n, reason: 'walking', frame: this.frame };
        return false;
      }
      const gap = this.slot;
      if (!this.available[gap][n]) {
        this.penaltyMs += cfg.invalid_pick_penalty_ms;
        this.lastAction = {
          type: 'pick_invalid', index: n, reason: 'unavailable', gap,
          penalty_ms: cfg.invalid_pick_penalty_ms, frame: this.frame,
        };
        return false;
      }
      const plankId = this.orders[gap][n];
      this.available[gap][n] = false;
      if (plankId === this.plan.gapTypes[gap]) {
        this.bridge[gap] = plankId;
        this.phase = 'walking';
        this.walkEndMs = this.elapsedMs + cfg.walk_ms;
        this.lastAction = { type: 'plank_placed', index: n, gap, plank: this.plankKey(plankId), frame: this.frame };
        return true;
      }
      this.penaltyMs += cfg.wrong_pick_penalty_ms;
      this.lastAction = {
        type: 'plank_rejected', index: n, gap, plank: this.plankKey(plankId),
        penalty_ms: cfg.wrong_pick_penalty_ms, frame: this.frame,
      };
      return false;
    }

    applyInput(action) {
      const text = String(action);
      const cut = text.indexOf(':');
      const kind = cut === -1 ? text : text.slice(0, cut);
      const arg = cut === -1 ? '' : text.slice(cut + 1);
      if (kind === 'pick') {
        if (!/^-?\d+$/.test(arg)) {
          this.lastAction = { type: 'input_invalid', raw: text, frame: this.frame };
          return false;
        }
        return this.pickPlank(parseInt(arg, 10));
      }
      this.lastAction = { type: 'input_unknown', raw: text, frame: this.frame };
      return false;
    }

    applyTide() {
      const gap = this.slot;
      const avail = [];
      for (let i = 0; i < this.cfg.plank_options; i += 1) {
        if (this.available[gap][i]) avail.push(i);
      }
      if (avail.length < 2) return false;
      const first = this.tideRng.randbelow(avail.length);
      let second = this.tideRng.randbelow(avail.length - 1);
      if (second >= first) second += 1;
      const a = avail[first];
      const b = avail[second];
      const row = this.orders[gap];
      const tmp = row[a];
      row[a] = row[b];
      row[b] = tmp;
      this.tideCount += 1;
      this.lastAction = { type: 'tide_swapped', gap, a, b, frame: this.frame };
      return true;
    }

    onFrame(inputs) {
      const cfg = this.cfg;
      const inputList = (inputs || []).slice();
      if (this.phase === 'win' || this.phase === 'fail') {
        // Timecode keeps advancing so frozen frames stay aligned with the video.
        this.frame += 1;
        return this.snapshot(inputList, true);
      }
      this.frame += 1;
      this.elapsedMs = baseMs(this.frame, cfg.fps) + this.penaltyMs;
      this.lastAction = null;

      if (this.phase === 'walking' && this.elapsedMs >= this.walkEndMs) {
        this.slot += 1;
        if (this.slot >= cfg.gap_count) {
          this.phase = 'win';
          this.lastAction = { type: 'bank_reached', slot: this.slot, elapsed_ms: round3(this.elapsedMs), frame: this.frame };
        } else {
          this.phase = 'select';
          this.lastAction = { type: 'arrived_next_gap', gap: this.slot, frame: this.frame };
        }
      }

      if (this.phase === 'select' && this.frame % this.plan.tidePeriodFrames === 0) {
        this.applyTide();
      }

      for (let i = 0; i < inputList.length; i += 1) this.applyInput(inputList[i]);

      this.elapsedMs = baseMs(this.frame, cfg.fps) + this.penaltyMs;
      if (this.phase !== 'win' && this.elapsedMs > cfg.time_limit_ms) {
        this.phase = 'fail';
        this.lastAction = { type: 'timeout', elapsed_ms: round3(this.elapsedMs), limit_ms: cfg.time_limit_ms, frame: this.frame };
      }
      return this.snapshot(inputList, false);
    }

    characterX() {
      const cfg = this.cfg;
      const left = 30.0;
      const span = 260.0;
      const step = span / cfg.gap_count;
      let x = left + this.slot * step;
      if (this.phase === 'walking') {
        const remaining = Math.max(0.0, this.walkEndMs - this.elapsedMs);
        const progress = 1.0 - Math.min(1.0, remaining / cfg.walk_ms);
        x += progress * step;
      }
      return round3(x);
    }

    formatAction(action) {
      const kind = (action && action.type) || 'unknown';
      switch (kind) {
        case 'level_start': return 'level_start';
        case 'plank_placed': return `plank_placed:gap=${action.gap}:index=${action.index}:plank=${action.plank}`;
        case 'plank_rejected': return `plank_rejected:gap=${action.gap}:index=${action.index}:plank=${action.plank}:penalty_ms=${action.penalty_ms}`;
        case 'pick_invalid': {
          const suffix = action.penalty_ms !== undefined ? `:penalty_ms=${action.penalty_ms}` : '';
          return `pick_invalid:index=${action.index}:reason=${action.reason}${suffix}`;
        }
        case 'pick_blocked': return `pick_blocked:index=${action.index}:reason=${action.reason}`;
        case 'arrived_next_gap': return `arrived_next_gap:gap=${action.gap}`;
        case 'bank_reached': return `bank_reached:frame=${action.frame}:elapsed_ms=${action.elapsed_ms}`;
        case 'timeout': return `timeout:frame=${action.frame}:elapsed_ms=${action.elapsed_ms}:limit_ms=${action.limit_ms}`;
        case 'tide_swapped': return `tide_swapped:gap=${action.gap}:a=${action.a}:b=${action.b}`;
        case 'input_frozen': return `input_frozen:attempted=${action.attempted.join('|')}`;
        case 'input_invalid': return `input_invalid:raw=${action.raw}`;
        case 'input_unknown': return `input_unknown:raw=${action.raw}`;
        default: return kind;
      }
    }

    visibleAction(inputList, frozen) {
      if (frozen) {
        if (inputList.length) {
          return `input_frozen:attempted=${inputList.join('|')}`;
        }
        return 'frozen_idle';
      }
      if (this.lastAction && this.lastAction.frame === this.frame) {
        return this.formatAction(this.lastAction);
      }
      if (this.phase === 'walking') return `walking:gap=${this.slot}`;
      return 'idle';
    }

    snapshot(inputList, frozen) {
      const cfg = this.cfg;
      const safeSlot = Math.min(this.slot, cfg.gap_count - 1);
      const options = [];
      for (let i = 0; i < cfg.plank_options; i += 1) {
        const plankId = this.orders[safeSlot][i];
        const plank = this.planksData.planks[plankId];
        options.push({
          index: i,
          plank: plank.key,
          span_m: plank.span_m,
          load_kg: plank.load_kg,
          available: this.available[safeSlot][i],
        });
      }
      return {
        frame: this.frame,
        t_ms: round3(baseMs(this.frame, cfg.fps)),
        fps: cfg.fps,
        scene: cfg.scene,
        seed: this.plan.seed,
        elapsed_ms: round3(this.elapsedMs),
        remaining_ms: round3(Math.max(0.0, cfg.time_limit_ms - this.elapsedMs)),
        input: inputList.slice(),
        visible_action: this.visibleAction(inputList, frozen),
        result_state: this.resultState,
        frozen: frozen,
        slot: this.slot,
        penalty_ms: this.penaltyMs,
        bridge: this.bridge.slice(),
        gap_need: this.gapRequirement(),
        options,
        character_x: this.characterX(),
      };
    }
  }

  // ---- Browser UI (skipped when loaded from Node for parity tests) ----
  function initBrowser() {
    const data = root.BRIDGE_DATA;
    if (!data) return;
    const cfg = data.config;
    const planksData = { planks: data.planks, gap_requirements: data.gap_requirements, assets: data.assets };
    const canvas = document.getElementById('stage');
    const ctx = canvas.getContext('2d');
    const statusEl = document.getElementById('status');
    const metaEl = document.getElementById('meta');
    const restartBtn = document.getElementById('restart');

    const W = canvas.width;
    const H = canvas.height;
    const S = W / cfg.canvas.width;
    const assetBase = '../';
    const images = {};
    for (const plank of data.planks) {
      const img = new Image();
      img.src = assetBase + plank.texture;
      images[plank.key] = img;
    }
    const sounds = {};
    for (const name of ['pick_sound', 'tide_sound']) {
      const audio = new Audio(assetBase + data.assets[name]);
      audio.preload = 'auto';
      sounds[name] = audio;
    }

    let game = new BridgeGame(cfg, planksData, cfg.seed);
    let snapshot = game.snapshot([], false);
    let pending = [];
    let lastTs = null;
    let accumulator = 0;
    const stepMs = 1000 / cfg.fps;
    let lastTideCount = 0;

    function plankOf(key) {
      return data.planks.find((p) => p.key === key);
    }

    function draw() {
      const ev = snapshot;
      const cw = cfg.canvas_width;
      const ch = cfg.canvas_height;
      ctx.setTransform(S, 0, 0, S, 0, 0);
      ctx.imageSmoothingEnabled = false;
      ctx.fillStyle = '#0c1424';
      ctx.fillRect(0, 0, cw, ch);
      ctx.fillStyle = '#12243c';
      ctx.fillRect(0, 44, cw, 18);
      ctx.fillStyle = '#12405c';
      ctx.fillRect(0, 62, cw, 70);
      ctx.fillStyle = '#1a5676';
      for (let y = 76; y < 132; y += 22) ctx.fillRect(0, y, cw, 1);
      ctx.fillStyle = '#5c4a32';
      ctx.fillRect(0, 62, 44, 70);
      ctx.fillRect(276, 62, cw - 276, 70);
      ctx.fillStyle = '#423422';
      ctx.fillRect(38, 62, 6, 70);
      ctx.fillRect(276, 62, 6, 70);

      const gapCount = cfg.gap_count;
      const left = 48;
      const usable = 276 - left - 4;
      const slotW = Math.floor(usable / gapCount);
      for (let g = 0; g < gapCount; g += 1) {
        const sx = left + g * slotW;
        const placed = ev.bridge[g];
        if (placed !== null) {
          const plank = data.planks[placed];
          ctx.fillStyle = `rgb(${plank.color[0]},${plank.color[1]},${plank.color[2]})`;
          ctx.fillRect(sx, 92, slotW - 4, 10);
          const img = images[plank.key];
          if (img && img.complete && img.naturalWidth > 0) {
            ctx.globalAlpha = 0.55;
            ctx.drawImage(img, sx, 92, slotW - 4, 10);
            ctx.globalAlpha = 1;
          }
        } else {
          ctx.fillStyle = '#342c24';
          ctx.fillRect(sx, 92, slotW - 4, 10);
          ctx.fillStyle = '#5c5040';
          for (let dx = sx + 2; dx < sx + slotW - 6; dx += 8) ctx.fillRect(dx, 97, 4, 2);
        }
        if (g === ev.slot && ev.result_state === 'playing') {
          ctx.strokeStyle = '#f5d76e';
          ctx.lineWidth = 1;
          ctx.strokeRect(sx - 1.5, 90, slotW - 1, 14);
        }
      }

      ctx.fillStyle = '#f5d76e';
      const cx = Math.max(42, Math.min(268, Math.round(ev.character_x)));
      ctx.fillRect(cx, 78, 8, 14);
      ctx.fillRect(cx + 2, 74, 4, 4);

      // HUD
      ctx.font = 'bold 11px monospace';
      ctx.textBaseline = 'top';
      const remaining = ev.remaining_ms / 1000;
      ctx.fillStyle = remaining <= 3 ? '#ef6b6b' : '#e8eef6';
      ctx.fillText(`TIME ${remaining.toFixed(1)}`, 6, 6);
      ctx.fillStyle = '#e8eef6';
      ctx.fillText(`GAP ${Math.min(ev.slot + 1, gapCount)}/${gapCount}`, 112, 6);
      ctx.fillStyle = '#8ea2ba';
      ctx.fillText(`SEED ${ev.seed}`, 246, 6);
      ctx.fillText(`BRIDGE ${cfg.difficulty.toUpperCase()}`, 6, 20);
      ctx.fillStyle = ev.penalty_ms ? '#ef6b6b' : '#8ea2ba';
      ctx.fillText(`PENALTY ${ev.penalty_ms}`, 112, 20);
      const need = ev.gap_need;
      ctx.fillStyle = '#f5d76e';
      ctx.fillText('NEED', 6, 34);
      ctx.fillStyle = '#e8eef6';
      ctx.fillText(`SPAN ${need.span_min_m.toFixed(2)}-${need.span_max_m.toFixed(2)}  LOAD ${need.load_min_kg}KG`, 40, 34);

      // Option cards
      const margin = 6;
      const cardW = Math.floor((cw - margin * 2 - (ev.options.length - 1) * 3) / ev.options.length);
      ev.options.forEach((opt, i) => {
        const x = margin + i * (cardW + 3);
        const plank = plankOf(opt.plank);
        ctx.fillStyle = opt.available ? '#162236' : '#22262e';
        ctx.fillRect(x, 138, cardW, 22);
        ctx.strokeStyle = '#3c4e64';
        ctx.lineWidth = 1;
        ctx.strokeRect(x + 0.5, 138.5, cardW - 1, 21);
        ctx.fillStyle = opt.available ? `rgb(${plank.color[0]},${plank.color[1]},${plank.color[2]})` : '#464a50';
        ctx.fillRect(x + 2, 140, 4, 18);
        ctx.fillStyle = opt.available ? '#e8eef6' : '#8ea2ba';
        ctx.fillText(`${opt.index} ${plank.name}`, x + 9, 140);
        ctx.fillText(`${plank.span_m.toFixed(1)}M ${plank.load_kg}KG`, x + 9, 151);
      });

      // Status strip
      ctx.fillStyle = '#080c14';
      ctx.fillRect(0, 163, cw, ch - 163);
      ctx.fillStyle = ev.frozen ? '#f5d76e' : '#e8eef6';
      ctx.fillText(ev.visible_action.toUpperCase().slice(0, 52), 6, 168);

      if (ev.result_state !== 'playing') {
        ctx.fillStyle = '#080c14';
        ctx.fillRect(0, 56, cw, 34);
        ctx.strokeStyle = '#8ea2ba';
        ctx.beginPath(); ctx.moveTo(0, 56.5); ctx.lineTo(cw, 56.5); ctx.moveTo(0, 89.5); ctx.lineTo(cw, 89.5); ctx.stroke();
        ctx.font = 'bold 22px monospace';
        ctx.textAlign = 'center';
        ctx.fillStyle = ev.result_state === 'win' ? '#7ad67a' : '#ef6b6b';
        const title = ev.result_state === 'win'
          ? `WIN ${(ev.elapsed_ms / 1000).toFixed(2)}S`
          : `FAIL TIME UP ${(ev.elapsed_ms / 1000).toFixed(2)}S`;
        ctx.fillText(title, cw / 2, 60);
        ctx.font = 'bold 11px monospace';
        ctx.fillStyle = '#f5d76e';
        if (ev.frozen) ctx.fillText('INPUT FROZEN', cw / 2, 80);
        ctx.textAlign = 'left';
      }
      ctx.textBaseline = 'alphabetic';
    }

    function setStatus() {
      if (snapshot.result_state === 'playing') {
        statusEl.textContent = game.phase === 'walking'
          ? '角色过桥中… 等待落脚'
          : `当前缺口 ${snapshot.slot + 1}/${cfg.gap_count}：选择唯一同时满足跨距与承重的桥板`;
      } else if (snapshot.result_state === 'win') {
        statusEl.textContent = `通关！用时 ${(snapshot.elapsed_ms / 1000).toFixed(2)}s（含罚时 ${snapshot.penalty_ms}ms）——按 R 重开`;
      } else {
        statusEl.textContent = `超时失败（${(snapshot.elapsed_ms / 1000).toFixed(2)}s > ${(cfg.time_limit_ms / 1000).toFixed(1)}s）——按 R 重开`;
      }
    }

    function reset() {
      game = new BridgeGame(cfg, planksData, cfg.seed);
      snapshot = game.snapshot([], false);
      pending = [];
      accumulator = 0;
      lastTs = null;
      lastTideCount = 0;
      setStatus();
      draw();
    }

    function pick(n) {
      if (snapshot.result_state !== 'playing') return;
      pending.push(`pick:${n}`);
    }

    function step(ts) {
      if (lastTs === null) lastTs = ts;
      accumulator += ts - lastTs;
      lastTs = ts;
      let steps = 0;
      while (accumulator >= stepMs && steps < 5) {
        accumulator -= stepMs;
        const inputs = pending;
        pending = [];
        snapshot = game.onFrame(inputs);
        steps += 1;
        if (game.tideCount > lastTideCount) {
          lastTideCount = game.tideCount;
          try { sounds.tide_sound.currentTime = 0; sounds.tide_sound.play(); } catch (err) { /* ignore */ }
        } else if (inputs.some((a) => a.startsWith('pick:'))) {
          try { sounds.pick_sound.currentTime = 0; sounds.pick_sound.play(); } catch (err) { /* ignore */ }
        }
      }
      if (steps > 0) {
        draw();
        setStatus();
      }
      root.requestAnimationFrame(step);
    }

    root.addEventListener('keydown', (event) => {
      if (event.key === 'r' || event.key === 'R') {
        reset();
        return;
      }
      const index = ['1', '2', '3', '4'].indexOf(event.key);
      if (index !== -1) {
        event.preventDefault();
        pick(index);
      }
    });
    restartBtn.addEventListener('click', reset);
    canvas.addEventListener('click', (event) => {
      const rect = canvas.getBoundingClientRect();
      const px = ((event.clientX - rect.left) / rect.width) * cfg.canvas_width;
      const py = ((event.clientY - rect.top) / rect.height) * cfg.canvas_height;
      if (py < 136 || py > 162) return;
      const margin = 6;
      const cardW = Math.floor((cfg.canvas_width - margin * 2 - (cfg.plank_options - 1) * 3) / cfg.plank_options);
      const idx = Math.floor((px - margin) / (cardW + 3));
      if (idx >= 0 && idx < cfg.plank_options && px - margin - idx * (cardW + 3) <= cardW) pick(idx);
    });

    setStatus();
    draw();
    root.requestAnimationFrame(step);
  }

  const api = { SplitMix64, buildPlan, BridgeGame };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.BridgeCrossing = api;
    if (typeof document !== 'undefined') {
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initBrowser);
      } else {
        initBrowser();
      }
    }
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
