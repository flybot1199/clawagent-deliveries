/* BrickFall deterministic gameplay core (browser + Node).
 * Mirrors brickfall/engine/sim.py and brickfall/game_logic.gd.
 * All gameplay parameters come from BRICKFALL_CONFIG (config.js <- config.json).
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('./config.js'));
  } else {
    root.BrickFall = factory(root.BRICKFALL_CONFIG);
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function (DEFAULT_CONFIG) {
  'use strict';

  var MASK32 = 0xFFFFFFFF;

  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = (a ^ (a >>> 15)) >>> 0;
      t = Math.imul(t, 1 | a) >>> 0;
      var inner = Math.imul((t ^ (t >>> 7)) >>> 0, 61 | t) >>> 0;
      t = (((t + inner) >>> 0) ^ t) >>> 0;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function clamp(v, lo, hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
  }

  function round3(v) {
    return Math.round(v * 1000) / 1000;
  }

  function RunSession(seed, cfg) {
    var game = cfg.game;
    this._game = game;
    this.seed = seed | 0;
    this.width = game.width;
    this.height = game.height;
    this.fps = game.fps;
    this.paddle_width = game.paddle_width;
    this.paddle_height = game.paddle_height;
    this.paddle_y = game.paddle_y;
    this.paddle_speed = game.paddle_speed;
    this.paddle_deadzone = game.paddle_deadzone;
    this.ball_radius = game.ball_radius;
    this.ball_speed = game.ball_speed;
    this.bounce_max_factor = game.bounce_max_factor;
    this.brick_rows = game.brick_rows;
    this.brick_cols = game.brick_cols;
    this.brick_width = game.brick_width;
    this.brick_height = game.brick_height;
    this.brick_left = game.brick_left;
    this.brick_top = game.brick_top;
    this.brick_gap_x = game.brick_gap_x;
    this.brick_gap_y = game.brick_gap_y;
    this.hp_choices = game.brick_hp_choices.slice();
    this.score_per_hit = game.score_per_hit;
    this.score_clear_bonus = game.score_clear_bonus;
    this.launch_vx_factor = game.launch_vx_factor;

    var rng = mulberry32(this.seed);
    this.bricks_alive = 0;
    this.bricks_tough = 0;
    var total = this.brick_rows * this.brick_cols;
    for (var index = 0; index < total; index++) {
      this.bricks_alive = (this.bricks_alive | (1 << index)) >>> 0;
      var hp = this.hp_choices[Math.floor(rng() * this.hp_choices.length)];
      if (hp > 1) {
        this.bricks_tough = (this.bricks_tough | (1 << index)) >>> 0;
      }
    }

    this.paddle_x = this.width / 2;
    this.ball_x = this.width / 2;
    this.ball_y = this.paddle_y - this.ball_radius - 1;
    var direction = Math.floor(rng() * 2) === 0 ? 1 : -1;
    this.ball_vx = this.ball_speed * this.launch_vx_factor * direction;
    this.ball_vy = -Math.sqrt(
      Math.max(0, this.ball_speed * this.ball_speed - this.ball_vx * this.ball_vx)
    );
    this.score = 0;
    this.status = 'running';
    this.end_reason = '';
    this.frame = 0;
    this.paddle_bounces = 0;
    this.pending_input = 0;
    this.ended = false;
  }

  RunSession.prototype.ApplyInput = function (dx) {
    if (dx > 1) this.pending_input = 1;
    else if (dx < -1) this.pending_input = -1;
    else this.pending_input = dx | 0;
  };

  RunSession.prototype.OnFrame = function (dt) {
    if (this.ended) return;
    var steps = Math.round(dt * this.fps);
    if (steps < 1) steps = 1;
    for (var i = 0; i < steps; i++) {
      if (this.ended) break;
      this._step();
    }
    if (!this.ended && this.frame >= this._game.max_frames) {
      this.EndSession('timeout');
    }
  };

  RunSession.prototype.EndSession = function (reason) {
    this.ended = true;
    this.end_reason = reason;
    if (reason === 'win') this.status = 'win';
    else if (reason === 'ball_lost') this.status = 'lose';
    else this.status = 'timeout';
  };

  RunSession.prototype._step = function () {
    var dx = this.pending_input;
    this.pending_input = 0;
    this.paddle_x = clamp(
      this.paddle_x + dx * this.paddle_speed,
      this.paddle_width / 2,
      this.width - this.paddle_width / 2
    );

    var radius = this.ball_radius;
    this.ball_x += this.ball_vx;
    this.ball_y += this.ball_vy;

    if (this.ball_x - radius < 0) {
      this.ball_x = radius;
      this.ball_vx = Math.abs(this.ball_vx);
    } else if (this.ball_x + radius > this.width) {
      this.ball_x = this.width - radius;
      this.ball_vx = -Math.abs(this.ball_vx);
    }
    if (this.ball_y - radius < 0) {
      this.ball_y = radius;
      this.ball_vy = Math.abs(this.ball_vy);
    }

    this._collidePaddle();
    this._collideBrick();

    this.frame += 1;

    if (this.bricks_alive === 0) {
      this.score += this.score_clear_bonus;
      this.EndSession('win');
      return;
    }
    if (this.ball_y - radius > this.height) {
      this.EndSession('ball_lost');
    }
  };

  RunSession.prototype._collidePaddle = function () {
    var radius = this.ball_radius;
    var half = this.paddle_width / 2;
    if (this.ball_vy <= 0) return;
    if (this.ball_y + radius < this.paddle_y) return;
    if (this.ball_y - radius > this.paddle_y + this.paddle_height) return;
    if (this.ball_x < this.paddle_x - half - radius) return;
    if (this.ball_x > this.paddle_x + half + radius) return;
    var offset = clamp((this.ball_x - this.paddle_x) / half, -1, 1);
    this.ball_vx = offset * this.bounce_max_factor * this.ball_speed;
    this.ball_vy = -Math.sqrt(
      Math.max(0, this.ball_speed * this.ball_speed - this.ball_vx * this.ball_vx)
    );
    this.ball_y = this.paddle_y - radius;
    this.paddle_bounces += 1;
  };

  RunSession.prototype._brickRect = function (index) {
    var row = Math.floor(index / this.brick_cols);
    var col = index % this.brick_cols;
    var bx = this.brick_left + col * (this.brick_width + this.brick_gap_x);
    var by = this.brick_top + row * (this.brick_height + this.brick_gap_y);
    return [bx, by, bx + this.brick_width, by + this.brick_height];
  };

  RunSession.prototype._collideBrick = function () {
    var radius = this.ball_radius;
    var total = this.brick_rows * this.brick_cols;
    for (var index = 0; index < total; index++) {
      if (!((this.bricks_alive >>> index) & 1)) continue;
      var rect = this._brickRect(index);
      var bx0 = rect[0], by0 = rect[1], bx1 = rect[2], by1 = rect[3];
      var cx = clamp(this.ball_x, bx0, bx1);
      var cy = clamp(this.ball_y, by0, by1);
      var ddx = this.ball_x - cx;
      var ddy = this.ball_y - cy;
      if (ddx * ddx + ddy * ddy > radius * radius) continue;
      var overlapX = Math.min(this.ball_x + radius, bx1) - Math.max(this.ball_x - radius, bx0);
      var overlapY = Math.min(this.ball_y + radius, by1) - Math.max(this.ball_y - radius, by0);
      if (overlapY <= overlapX) {
        if (this.ball_vy > 0) this.ball_y = by0 - radius;
        else this.ball_y = by1 + radius;
        this.ball_vy = -this.ball_vy;
      } else {
        if (this.ball_vx > 0) this.ball_x = bx0 - radius;
        else this.ball_x = bx1 + radius;
        this.ball_vx = -this.ball_vx;
      }
      var bit = 1 << index;
      if (this.bricks_tough & bit) {
        this.bricks_tough = (this.bricks_tough & ~bit) >>> 0;
      } else {
        this.bricks_alive = (this.bricks_alive & ~bit) >>> 0;
      }
      this.score += this.score_per_hit;
      return;
    }
  };

  RunSession.prototype.resultState = function () {
    return {
      ball: [round3(this.ball_x), round3(this.ball_y)],
      vel: [round3(this.ball_vx), round3(this.ball_vy)],
      paddle: round3(this.paddle_x),
      bricks_alive: this.bricks_alive >>> 0,
      bricks_tough: this.bricks_tough >>> 0,
      score: this.score,
      status: this.status
    };
  };

  function autopilotInput(session, offsets, deadzone) {
    var offset = offsets[session.paddle_bounces % offsets.length];
    var target = session.ball_x + offset;
    var delta = target - session.paddle_x;
    if (Math.abs(delta) <= deadzone) return 0;
    return delta > 0 ? 1 : -1;
  }

  function simulate(cfg) {
    cfg = cfg || DEFAULT_CONFIG;
    var game = cfg.game;
    var traj = cfg.trajectory;
    var dt = 1.0 / game.fps;
    var session = new RunSession(traj.seed, cfg);
    var events = [];
    var index = 0;
    while (!session.ended) {
      var dx = autopilotInput(session, traj.autopilot_offsets, game.paddle_deadzone);
      session.ApplyInput(dx);
      session.OnFrame(dt);
      events.push({
        frame: index,
        input: { dx: dx },
        result_state: session.resultState(),
        ts_ms: Math.round(index * 1000.0 / game.fps * 1000) / 1000
      });
      index += 1;
      if (index > game.max_frames + 1) throw new Error('simulation did not terminate');
    }
    return { events: events, session: session };
  }

  var api = {
    mulberry32: mulberry32,
    RunSession: RunSession,
    autopilotInput: autopilotInput,
    simulate: simulate,
    clamp: clamp,
    round3: round3
  };

  if (typeof module === 'object' && module.exports && require.main === module) {
    var args = process.argv.slice(2);
    var opts = { events: false };
    for (var i = 0; i < args.length; i++) {
      if (args[i] === '--events') opts.events = true;
      else if (args[i] === '--seed') { opts.seed = parseInt(args[++i]); }
      else if (args[i] === '--max-frames') { opts.maxFrames = parseInt(args[++i]); }
      else if (args[i] === '--fps') { opts.fps = parseInt(args[++i]); }
      else if (args[i] === '--headless') { /* accepted: node is always headless */ }
    }
    var cfg = JSON.parse(JSON.stringify(DEFAULT_CONFIG));
    if (opts.seed !== undefined) cfg.trajectory.seed = opts.seed;
    if (opts.maxFrames !== undefined) cfg.game.max_frames = opts.maxFrames;
    if (opts.fps !== undefined) cfg.game.fps = opts.fps;
    var result = simulate(cfg);
    if (opts.events) {
      result.events.forEach(function (ev) { process.stdout.write(JSON.stringify(ev) + '\n'); });
    } else {
      var last = result.events[result.events.length - 1];
      process.stdout.write(JSON.stringify({
        frames: result.events.length,
        status: result.session.status,
        end_reason: result.session.end_reason,
        score: result.session.score,
        final_result_state: last.result_state
      }) + '\n');
    }
  }

  return api;
});
