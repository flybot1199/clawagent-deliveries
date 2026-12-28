/* engine.js — deterministic tower-defense session core (isomorphic HTML5 build).
 * Mirrors tower-defense/main.gd + wave_logic.gd + event_recorder.gd.
 *
 * Public entry points (mirroring the Godot project):
 *   RunSession(seed)  -> resets run state and spawns wave 1
 *   OnFrame(dt)       -> advances one tick, returns the recorded frame event
 *   EndSession(reason)-> ends the session with "victory" | "defeat" | "manual"
 *
 * All simulation arithmetic is integer-only so the Godot and JS builds produce
 * identical events. Every tunable is read from config/game_config.json.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('./wave_logic.js'), require('./event_recorder.js'));
  } else {
    root.TowerDefenseEngine = factory(root.WaveLogic, root.EventRecorder);
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function (WaveLogic, EventRecorderModule) {
  'use strict';

  const EventRecorder = EventRecorderModule.EventRecorder;
  const tsMsFor = EventRecorderModule.tsMsFor;
  const buildVisibleAction = EventRecorderModule.buildVisibleAction;

  // Integer division for non-negative operands (identical to GDScript int division).
  function idiv(a, b) {
    return Math.floor(a / b);
  }

  function applyEnvOverrides(config, env) {
    const copy = JSON.parse(JSON.stringify(config));
    const map = config.env_overrides || {};
    const source = env || {};
    Object.keys(map).forEach(function (envName) {
      if (source[envName] !== undefined && source[envName] !== '') {
        const value = parseInt(source[envName], 10);
        if (Number.isNaN(value)) {
          throw new Error('Invalid integer for ' + envName + ': ' + source[envName]);
        }
        copy[map[envName]] = value;
      }
    });
    return copy;
  }

  function buildPath(waypointsCells, cellSteps) {
    const points = waypointsCells.map(function (p) { return [p[0] * cellSteps, p[1] * cellSteps]; });
    const segments = [];
    const pathCells = {};
    let offset = 0;
    for (let i = 0; i < points.length - 1; i++) {
      const x1 = points[i][0];
      const y1 = points[i][1];
      const x2 = points[i + 1][0];
      const y2 = points[i + 1][1];
      if (x1 !== x2 && y1 !== y2) {
        throw new Error('Path segment must be axis-aligned');
      }
      const len = Math.abs(x2 - x1) + Math.abs(y2 - y1);
      const stepX = x1 === x2 ? 0 : (x2 > x1 ? 1 : -1);
      const stepY = y1 === y2 ? 0 : (y2 > y1 ? 1 : -1);
      segments.push({ x1: x1, y1: y1, x2: x2, y2: y2, start: offset, len: len });
      // Collect traversed grid cells in cell coordinates.
      const cx1 = waypointsCells[i][0];
      const cy1 = waypointsCells[i][1];
      const cx2 = waypointsCells[i + 1][0];
      const cy2 = waypointsCells[i + 1][1];
      const csx = cx1 === cx2 ? 0 : (cx2 > cx1 ? 1 : -1);
      const csy = cy1 === cy2 ? 0 : (cy2 > cy1 ? 1 : -1);
      let cx = cx1;
      let cy = cy1;
      pathCells[cx + ',' + cy] = true;
      while (cx !== cx2 || cy !== cy2) {
        cx += csx;
        cy += csy;
        pathCells[cx + ',' + cy] = true;
      }
      offset += len;
    }
    return { segments: segments, totalSteps: offset, pathCells: pathCells };
  }

  function pathPosition(path, posSteps) {
    const total = path.totalSteps;
    const clamped = posSteps < 0 ? 0 : (posSteps > total ? total : posSteps);
    for (let i = 0; i < path.segments.length; i++) {
      const seg = path.segments[i];
      if (clamped <= seg.start + seg.len) {
        const d = clamped - seg.start;
        const dx = seg.x2 === seg.x1 ? 0 : (seg.x2 > seg.x1 ? 1 : -1);
        const dy = seg.y2 === seg.y1 ? 0 : (seg.y2 > seg.y1 ? 1 : -1);
        return [seg.x1 + dx * d, seg.y1 + dy * d];
      }
    }
    const last = path.segments[path.segments.length - 1];
    return [last.x2, last.y2];
  }

  function formatInputAction(action) {
    if (!action) return 'none';
    if (action.action === 'build') {
      const cell = action.cell || [0, 0];
      return 'build:' + action.tower + '@' + cell[0] + ',' + cell[1];
    }
    if (action.action === 'quit') return 'quit';
    return String(action.action || 'none');
  }

  class Session {
    constructor(options) {
      this.baseConfig = options.config;
      this.config = applyEnvOverrides(options.config, options.env || {});
      this.sceneName = options.sceneName || this.config.default_scene;
      this.sceneConfig = this.config.scenes[this.sceneName];
      if (!this.sceneConfig) {
        throw new Error('Unknown scene: ' + this.sceneName);
      }
      this.versionSha = options.versionSha || '000000000000';
      this.initialSeed = options.seed !== undefined ? options.seed : this.config.seed_default;
      this.planActionsByFrame = {};
      const plan = options.inputPlan || { actions: [] };
      const self = this;
      (plan.actions || []).forEach(function (action) {
        const f = action.frame;
        if (!self.planActionsByFrame[f]) self.planActionsByFrame[f] = [];
        self.planActionsByFrame[f].push(action);
      });
      this.pendingInputs = [];
      this.recorder = new EventRecorder();
      this.waveLogic = new WaveLogic(this.config);
      this.path = buildPath(this.sceneConfig.path, this.config.cell_steps);
      this.ended = false;
      this.endReason = null;
      this.endFrame = null;
      this.frame = 0;
      this.seed = this.initialSeed >>> 0;
      this.rngState = 0;
      this.wave = 0;
      this.waveState = 'idle';
      this.spawnQueue = 0;
      this.spawnCooldown = 0;
      this.gapTimer = 0;
      this.baseHp = this.config.base_hp;
      this.gold = this.sceneConfig.starting_gold;
      this.score = 0;
      this.enemies = [];
      this.towers = [];
      this.nextEnemyId = 1;
      this.nextTowerId = 1;
      this.currentFx = null;
    }

    /* Entry point: reset per-seed state and start wave 1. */
    RunSession(seed) {
      if (seed !== undefined && seed !== null) {
        this.seed = seed >>> 0;
      }
      this.rngState = this.seed === 0 ? 0x9E3779B9 : this.seed;
      this.ended = false;
      this.endReason = null;
      this.endFrame = null;
      this.frame = 0;
      this.wave = 0;
      this.waveState = 'idle';
      this.spawnQueue = 0;
      this.spawnCooldown = 0;
      this.gapTimer = 0;
      this.baseHp = this.config.base_hp;
      this.gold = this.sceneConfig.starting_gold;
      this.score = 0;
      this.enemies = [];
      this.towers = [];
      this.nextEnemyId = 1;
      this.nextTowerId = 1;
      this.recorder = new EventRecorder();
      return this.waveLogic.SpawnWave(1, this);
    }

    NextRandom() {
      let x = this.rngState >>> 0;
      x ^= (x << 13) & 0xFFFFFFFF;
      x >>>= 0;
      x ^= x >>> 17;
      x ^= (x << 5) & 0xFFFFFFFF;
      x >>>= 0;
      this.rngState = x;
      return x;
    }

    QueueInput(action) {
      this.pendingInputs.push(action);
    }

    beginWave(n) {
      this.wave = n;
      this.waveState = 'spawning';
      this.spawnQueue = this.waveLogic.WaveEnemyCount(n, this.sceneConfig);
      this.spawnCooldown = 0;
      if (this.currentFx !== null) {
        this.currentFx.push('wave_start:' + n);
      }
    }

    EndSession(reason) {
      if (this.ended) return;
      if (reason !== 'victory' && reason !== 'defeat' && reason !== 'manual') {
        throw new Error('Unsupported end reason: ' + reason);
      }
      this.ended = true;
      this.endReason = reason;
      this.endFrame = this.frame;
      if (this.currentFx !== null) {
        this.currentFx.push('end:' + reason);
      }
    }

    collectInputs(frame) {
      const actions = [];
      const planned = this.planActionsByFrame[frame] || [];
      for (let i = 0; i < planned.length; i++) actions.push(planned[i]);
      const pending = this.pendingInputs;
      this.pendingInputs = [];
      for (let i = 0; i < pending.length; i++) actions.push(pending[i]);
      return actions;
    }

    applyBuild(action, fx) {
      const towerType = action.tower;
      const cell = action.cell || [0, 0];
      const x = cell[0];
      const y = cell[1];
      const spec = this.config.towers[towerType];
      if (!spec) {
        fx.push('reject:unknown_tower:' + towerType);
        return;
      }
      if (x < 0 || y < 0 || x >= this.config.grid_cols || y >= this.config.grid_rows) {
        fx.push('reject:out_of_bounds:' + towerType + '@' + x + ',' + y);
        return;
      }
      if (this.path.pathCells[x + ',' + y]) {
        fx.push('reject:on_path:' + towerType + '@' + x + ',' + y);
        return;
      }
      for (let i = 0; i < this.towers.length; i++) {
        if (this.towers[i].x === x && this.towers[i].y === y) {
          fx.push('reject:occupied:' + towerType + '@' + x + ',' + y);
          return;
        }
      }
      if (this.gold < spec.cost) {
        fx.push('reject:no_gold:' + towerType + '@' + x + ',' + y);
        return;
      }
      const tower = {
        id: this.nextTowerId,
        type: towerType,
        x: x,
        y: y,
        cooldown: 0
      };
      this.nextTowerId += 1;
      this.gold -= spec.cost;
      this.towers.push(tower);
      fx.push('build:' + tower.id + ':' + towerType + '@' + x + ',' + y);
    }

    spawnEnemy(fx) {
      const waveBaseHp = this.waveLogic.WaveBaseHp(this.wave);
      const sceneHp = idiv(waveBaseHp * this.sceneConfig.enemy_hp_percent + 50, 100);
      const minPct = this.config.enemy_hp_variance_percent_min;
      const maxPct = this.config.enemy_hp_variance_percent_max;
      const roll = this.NextRandom() % (maxPct - minPct + 1);
      let hp = idiv(sceneHp * (minPct + roll) + 50, 100);
      if (hp < 1) hp = 1;
      const enemy = {
        id: this.nextEnemyId,
        hp: hp,
        pos: 0,
        slowFrames: 0,
        slowPercent: 0
      };
      this.nextEnemyId += 1;
      this.enemies.push(enemy);
      fx.push('spawn:' + enemy.id);
    }

    snapshotState(fx) {
      const enemies = this.enemies.slice().sort(function (a, b) { return a.id - b.id; }).map(function (e) {
        return [e.id, e.hp, e.pos, e.slowFrames, e.slowPercent];
      });
      const towers = this.towers.slice().sort(function (a, b) { return a.id - b.id; }).map(function (t) {
        return [t.id, t.type, t.x, t.y, t.cooldown];
      });
      return {
        wave: this.wave,
        wave_state: this.waveState,
        base_hp: this.baseHp,
        gold: this.gold,
        score: this.score,
        enemies: enemies,
        towers: towers,
        fx: fx.slice()
      };
    }

    /* Advance one tick and record one event line. */
    OnFrame(dt) {
      if (this.ended) return null;
      const frame = this.frame;
      const tickRate = this.config.tick_rate_hz;
      const fx = [];
      this.currentFx = fx;

      const inputs = this.collectInputs(frame);
      const inputString = inputs.length > 0 ? inputs.map(formatInputAction).join(';') : 'none';

      for (let i = 0; i < inputs.length; i++) {
        const action = inputs[i];
        if (action.action === 'build') {
          this.applyBuild(action, fx);
        } else if (action.action === 'quit') {
          fx.push('quit');
          this.EndSession('manual');
        }
      }

      let leaked = false;
      let waveCleared = false;

      if (!this.ended) {
        // 1) Spawn phase
        if (this.waveState === 'spawning' && this.spawnQueue > 0) {
          if (this.spawnCooldown > 0) this.spawnCooldown -= 1;
          if (this.spawnCooldown === 0) {
            this.spawnEnemy(fx);
            this.spawnQueue -= 1;
            this.spawnCooldown = this.config.spawn_interval_frames;
          }
        }

        // 2) Tower fire phase (towers sorted by id = build order)
        const towers = this.towers.slice().sort(function (a, b) { return a.id - b.id; });
        for (let ti = 0; ti < towers.length; ti++) {
          const tower = towers[ti];
          if (tower.cooldown > 0) {
            tower.cooldown -= 1;
            continue;
          }
          const spec = this.config.towers[tower.type];
          const tx = tower.x * this.config.cell_steps + idiv(this.config.cell_steps, 2);
          const ty = tower.y * this.config.cell_steps + idiv(this.config.cell_steps, 2);
          const range2 = spec.range_steps * spec.range_steps;
          let target = null;
          for (let ei = 0; ei < this.enemies.length; ei++) {
            const enemy = this.enemies[ei];
            const ep = pathPosition(this.path, enemy.pos);
            const dx = ep[0] - tx;
            const dy = ep[1] - ty;
            if (dx * dx + dy * dy <= range2) {
              if (target === null || enemy.pos > target.pos ||
                  (enemy.pos === target.pos && enemy.id < target.id)) {
                target = enemy;
              }
            }
          }
          if (target !== null) {
            target.hp -= spec.damage;
            if (spec.slow_frames > 0) {
              target.slowFrames = spec.slow_frames;
              target.slowPercent = spec.slow_percent;
            }
            fx.push('shot:' + tower.id + '->' + target.id);
            tower.cooldown = spec.cooldown_frames;
            if (target.hp <= 0) {
              this.score += this.config.score_per_kill;
              this.gold += this.config.gold_per_kill;
              fx.push('kill:' + target.id);
              this.enemies = this.enemies.filter(function (e) { return e.id !== target.id; });
            }
          }
        }

        // 3) Enemy movement phase
        const survivors = [];
        const baseSpeed = this.sceneConfig.enemy_speed_steps_per_frame;
        for (let ei = 0; ei < this.enemies.length; ei++) {
          const enemy = this.enemies[ei];
          let speed = baseSpeed;
          if (enemy.slowFrames > 0) {
            const slowed = idiv(baseSpeed * (100 - enemy.slowPercent), 100);
            speed = slowed < 1 ? 1 : slowed;
          }
          enemy.pos += speed;
          if (enemy.slowFrames > 0) {
            enemy.slowFrames -= 1;
            if (enemy.slowFrames === 0) enemy.slowPercent = 0;
          }
          if (enemy.pos >= this.path.totalSteps) {
            leaked = true;
            fx.push('leak:' + enemy.id);
            this.baseHp -= this.config.leak_damage;
          } else {
            survivors.push(enemy);
          }
        }
        this.enemies = survivors;
        if (this.baseHp <= 0) {
          this.baseHp = 0;
          this.EndSession('defeat');
        }

        // 4) Wave progression phase
        if (!this.ended) {
          if (this.waveState === 'spawning' && this.spawnQueue === 0 && this.enemies.length === 0) {
            this.score += this.config.score_per_wave;
            this.gold += this.config.gold_per_wave;
            waveCleared = true;
            fx.push('wave_clear:' + this.wave);
            if (this.wave >= this.config.max_waves) {
              // Wave max_waves cleared -> SpawnWave(max_waves + 1) ends the session as victory.
              this.waveLogic.SpawnWave(this.wave + 1, this);
            } else {
              this.waveState = 'gap';
              this.gapTimer = this.config.wave_gap_frames;
            }
          } else if (this.waveState === 'gap') {
            if (this.gapTimer > 0) this.gapTimer -= 1;
            if (this.gapTimer === 0) {
              this.waveLogic.SpawnWave(this.wave + 1, this);
            }
          }
        }

        // 5) Safety frame limit
        if (!this.ended && frame >= this.config.max_frames) {
          this.EndSession('defeat');
        }
      }

      let resultState = 'running';
      if (this.ended) {
        if (this.endReason === 'victory') resultState = 'victory';
        else if (this.endReason === 'manual') resultState = 'manual_quit';
        else resultState = 'defeat';
      } else if (waveCleared) {
        resultState = 'wave_cleared';
      } else if (leaked) {
        resultState = 'enemy_reached_core';
      }

      const state = this.snapshotState(fx);
      const visibleAction = buildVisibleAction(this.sceneName, state);
      const event = this.recorder.Record(
        frame, tickRate, inputString, visibleAction, resultState,
        this.sceneName, this.versionSha, this.seed, state
      );
      this.currentFx = null;
      this.frame += 1;
      return event;
    }

    /* Run until the session ends or maxFrames ticks have elapsed. */
    RunToEnd(maxFrames) {
      const limit = maxFrames !== undefined ? maxFrames : this.config.max_frames + 2;
      let guard = 0;
      while (!this.ended && guard < limit) {
        this.OnFrame(1.0 / this.config.tick_rate_hz);
        guard += 1;
      }
      return this.recorder.events;
    }

    Summary() {
      return {
        scene_name: this.sceneName,
        seed: this.seed,
        version_sha: this.versionSha,
        frame_count: this.recorder.events.length,
        end_reason: this.endReason,
        end_frame: this.endFrame,
        final_base_hp: this.baseHp,
        final_score: this.score,
        max_waves: this.config.max_waves,
        tick_rate_hz: this.config.tick_rate_hz
      };
    }
  }

  return {
    Session: Session,
    applyEnvOverrides: applyEnvOverrides,
    buildPath: buildPath,
    pathPosition: pathPosition,
    idiv: idiv,
    tsMsFor: tsMsFor
  };
});
