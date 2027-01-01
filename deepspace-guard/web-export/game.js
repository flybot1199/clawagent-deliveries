/* Deep Space Guard - deterministic game core (browser + Node).
 *
 * Mirrors scripts/ref_engine.py and deepspace-guard/scripts/game_engine.gd.
 * Every gameplay tunable is read from config/game_config.json; no tunable
 * numeric literal appears below (checked by scripts/check_no_hardcode.py).
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('./prng.js'));
  } else {
    root.DeepSpaceGuard = factory(root.DeepSpaceGuardPRNG);
  }
})(typeof self !== 'undefined' ? self : this, function (prng) {
  'use strict';

  function clamp(value, lo, hi) {
    if (value < lo) return lo;
    if (value > hi) return hi;
    return value;
  }

  function roundTo(value, decimals) {
    var r = Number(value.toFixed(decimals));
    return r === 0 ? 0 : r;
  }

  function Engine(config, seed, expectedResults) {
    this.cfg = JSON.parse(JSON.stringify(config));
    if (seed === undefined || seed === null) seed = this.cfg.rng.seed_default;
    this.seed = Number(seed);
    this.expectedResults = (expectedResults || ['victory']).slice();
    this.lastInput = { type: 'none', x: 0, y: 0 };
    this.scene = 'menu';
    this.resultState = 'menu';
    this.resultReason = '';
    this.sessionIndex = 0;
    this.gameFrame = 0;
    this.wave = 0;
    this.score = 0;
    this.hp = this.cfg.player.max_hp;
    this.invulnFrames = 0;
    this.bullets = [];
    this.nextBulletId = 0;
    this.rng = new prng.Mulberry32(this.seed);
    this.playerX = this.cfg.player.start_x;
    this.playerY = this.cfg.player.start_y;
    this.touchX = this.playerX;
    this.touchY = this.playerY;
  }

  Engine.prototype.resetSessionState = function () {
    this.gameFrame = 0;
    this.wave = 0;
    this.score = 0;
    this.hp = this.cfg.player.max_hp;
    this.invulnFrames = 0;
    this.bullets = [];
    this.nextBulletId = 0;
    this.rng = new prng.Mulberry32(this.seed);
    this.playerX = this.cfg.player.start_x;
    this.playerY = this.cfg.player.start_y;
    this.touchX = this.playerX;
    this.touchY = this.playerY;
  };

  Engine.prototype.startSession = function () {
    this.resetSessionState();
    this.scene = 'main';
    this.resultState = 'running';
    this.resultReason = '';
  };

  Engine.prototype.retrySession = function () {
    this.sessionIndex += 1;
    this.startSession();
  };

  Engine.prototype.buttonHit = function (key, x, y) {
    var btn = this.cfg.touch[key];
    return btn.x <= x && x <= btn.x + btn.w && btn.y <= y && y <= btn.y + btn.h;
  };

  Engine.prototype.applyInput = function (event) {
    this.lastInput = { type: 'none', x: 0, y: 0 };
    if (!event) return;
    var kind = event.type || 'none';
    var x = Number(event.x || 0);
    var y = Number(event.y || 0);
    if (kind === 'tap') {
      this.lastInput = { type: 'tap', x: x, y: y };
      if (this.scene === 'menu' && this.buttonHit('start_button', x, y)) {
        this.startSession();
      } else if (this.scene === 'end' && this.buttonHit('retry_button', x, y)) {
        this.retrySession();
      }
    } else if (kind === 'touch') {
      this.lastInput = { type: 'touch', x: x, y: y };
      if (this.scene === 'main' || this.scene === 'boss') {
        this.OnTouch(x, y);
      }
    }
  };

  Engine.prototype.OnTouch = function (x, y) {
    var margin = this.cfg.touch.margin;
    this.touchX = clamp(Number(x), margin, this.cfg.playfield.width - margin);
    this.touchY = clamp(Number(y), margin, this.cfg.playfield.height - margin);
  };

  Engine.prototype.SpawnWave = function (wave) {
    var waves = this.cfg.waves;
    var count = waves.base_count + (wave - 1) * waves.count_step;
    var bossPhase = wave >= this.cfg.session.boss_start_wave;
    var speed = this.cfg.bullet.speed;
    if (bossPhase) speed = speed * this.cfg.bullet.boss_speed_multiplier;
    var width = this.cfg.playfield.width;
    var radius = this.cfg.bullet.radius;
    var aimedModulo = waves.aimed_modulo;
    for (var i = 0; i < count; i++) {
      var rAim = this.rng.nextFloat();
      var rX = this.rng.nextFloat();
      var x;
      if (aimedModulo > 0 && i % aimedModulo === 0) {
        x = this.playerX + (rAim * 2 - 1) * waves.aim_jitter;
      } else {
        x = rX * width;
      }
      x = clamp(x, radius, width - radius);
      var y = -(radius + i * waves.spawn_spacing);
      var vx = this.cfg.bullet.drift * (rAim * 2 - 1);
      this.bullets.push({
        id: this.nextBulletId,
        x: x,
        y: y,
        vx: vx,
        vy: speed,
        kind: bossPhase ? 'boss' : 'normal'
      });
      this.nextBulletId += 1;
    }
  };

  Engine.prototype.EndSession = function (reason) {
    this.resultReason = reason;
    if (reason === 'time_survived') {
      this.resultState = 'victory';
      this.score += this.cfg.score.clear_bonus;
    } else {
      this.resultState = 'defeat';
    }
    this.scene = 'end';
  };

  Engine.prototype.OnFrame = function (dt) {
    if (this.scene !== 'main' && this.scene !== 'boss') return;
    var player = this.cfg.player;
    var playfield = this.cfg.playfield;
    var bulletCfg = this.cfg.bullet;
    var session = this.cfg.session;
    var scoreCfg = this.cfg.score;

    this.gameFrame += 1;

    var dx = this.touchX - this.playerX;
    var dy = this.touchY - this.playerY;
    var dist = Math.sqrt(dx * dx + dy * dy);
    var maxStep = player.speed * dt;
    if (dist <= maxStep) {
      this.playerX = this.touchX;
      this.playerY = this.touchY;
    } else if (dist > 0) {
      this.playerX += dx / dist * maxStep;
      this.playerY += dy / dist * maxStep;
    }
    this.playerX = clamp(this.playerX, player.radius, playfield.width - player.radius);
    this.playerY = clamp(this.playerY, player.radius, playfield.height - player.radius);

    this.wave = Math.floor((this.gameFrame - 1) / session.wave_frames) + 1;
    if ((this.gameFrame - 1) % session.wave_frames === 0) {
      this.SpawnWave(this.wave);
    }

    var radius = bulletCfg.radius;
    var moving = [];
    for (var i = 0; i < this.bullets.length; i++) {
      var b = this.bullets[i];
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      if (b.y - radius <= playfield.height && -radius <= b.x && b.x <= playfield.width + radius) {
        moving.push(b);
      }
    }
    this.bullets = moving;

    if (this.invulnFrames > 0) this.invulnFrames -= 1;

    var kept = [];
    var hitR = player.hit_radius + radius;
    for (var j = 0; j < this.bullets.length; j++) {
      var bb = this.bullets[j];
      var bx = bb.x - this.playerX;
      var by = bb.y - this.playerY;
      if (this.invulnFrames <= 0 && bx * bx + by * by <= hitR * hitR) {
        this.hp -= bulletCfg.damage;
        this.score -= scoreCfg.hit_penalty;
        if (this.score < 0) this.score = 0;
        this.invulnFrames = player.hit_invuln_frames;
      } else {
        kept.push(bb);
      }
    }
    this.bullets = kept;

    this.score += scoreCfg.survive_per_frame;
    this.scene = this.wave >= session.boss_start_wave ? 'boss' : 'main';

    if (this.gameFrame >= session.clear_frames) {
      this.EndSession('time_survived');
    } else if (this.hp <= 0) {
      this.EndSession('hp_depleted');
    }
  };

  Engine.prototype.tsMs = function (frame) {
    var fps = this.cfg.timing.fps;
    return Math.floor((frame * 1000 + Math.floor(fps / 2)) / fps);
  };

  Engine.prototype.expected = function () {
    if (this.scene === 'menu') return 'menu';
    if (this.scene === 'main' || this.scene === 'boss') return 'running';
    var idx = this.sessionIndex;
    if (idx >= this.expectedResults.length) idx = this.expectedResults.length - 1;
    return this.expectedResults[idx];
  };

  Engine.prototype.record = function (frame) {
    var decimals = this.cfg.trajectory.float_decimals;
    var bullets = [];
    for (var i = 0; i < this.bullets.length; i++) {
      var b = this.bullets[i];
      bullets.push({
        id: b.id,
        x: roundTo(b.x, decimals),
        y: roundTo(b.y, decimals),
        kind: b.kind
      });
    }
    return {
      frame: frame,
      ts_ms: this.tsMs(frame),
      scene_name: this.scene,
      input: {
        type: this.lastInput.type,
        x: roundTo(this.lastInput.x, decimals),
        y: roundTo(this.lastInput.y, decimals)
      },
      visible_action: {
        scene: this.scene,
        player: {
          x: roundTo(this.playerX, decimals),
          y: roundTo(this.playerY, decimals)
        },
        bullets: bullets,
        wave: this.wave,
        hp: this.hp,
        score: this.score
      },
      result_state: this.resultState,
      result_reason: this.resultReason,
      expected: this.expected()
    };
  };

  Engine.prototype.step = function (frame, event) {
    this.applyInput(event);
    var dt = 1.0 / this.cfg.timing.fps;
    this.OnFrame(dt);
    return this.record(frame);
  };

  function runSession(config, session) {
    var events = {};
    var list = session.events || [];
    for (var i = 0; i < list.length; i++) events[list[i].frame] = list[i];
    var engine = new Engine(config, session.seed, session.expected_results);
    var maxFrames = config.timing.max_frames;
    var hold = config.timing.end_hold_frames;
    var records = [];
    var endStart = null;
    for (var f = 0; f < maxFrames; f++) {
      var rec = engine.step(f, events[f]);
      records.push(rec);
      if (rec.scene_name === 'end') {
        if (endStart === null) endStart = f;
        var future = false;
        for (var k in events) {
          if (Number(k) > f) { future = true; break; }
        }
        if (!future && f - endStart >= hold) break;
      } else {
        endStart = null;
      }
    }
    return records;
  }

  return {
    Engine: Engine,
    runSession: runSession,
    clamp: clamp,
    roundTo: roundTo
  };
});
