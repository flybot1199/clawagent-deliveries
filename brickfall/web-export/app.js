/* BrickFall browser UI: playable live game + replay of trajectory/events.jsonl.
 * Deterministic core lives in game.js (same code path as Node headless).
 */
(function () {
  'use strict';
  var BF = globalThis.BrickFall;
  var cfg = JSON.parse(JSON.stringify(globalThis.BRICKFALL_CONFIG));

  var params = new URLSearchParams(location.search);
  if (params.has('seed')) cfg.trajectory.seed = parseInt(params.get('seed'));
  if (params.has('maxFrames')) cfg.game.max_frames = parseInt(params.get('maxFrames'));
  if (params.has('fps')) cfg.game.fps = parseInt(params.get('fps'));

  var canvas = document.getElementById('canvas');
  var ctx = canvas.getContext('2d');
  var overlay = document.getElementById('overlay');
  var hud = document.getElementById('hud');
  var metaEl = document.getElementById('meta');
  var versionEl = document.getElementById('version');
  versionEl.textContent = cfg.review && cfg.review.latest_version ? cfg.review.latest_version : '';

  var SCALE = canvas.width / cfg.game.width;
  var session = null;
  var state = null;
  var mode = 'idle'; // idle | live | replay | paused
  var autopilot = false;
  var pointerTarget = null;
  var keyLeft = false, keyRight = false;
  var replayEvents = null, replayIndex = 0;
  var accumulator = 0, lastTs = 0;
  var autoPaused = false;

  function newSession() {
    session = new BF.RunSession(cfg.trajectory.seed, cfg);
    state = session.resultState();
    accumulator = 0;
    autoPaused = false;
    mode = 'live';
    overlay.hidden = true;
  }

  function statusText(st) {
    if (!st) return '';
    if (st.status === 'win') return '通关！得分 ' + st.score;
    if (st.status === 'lose') return '球落底，得分 ' + st.score;
    if (st.status === 'timeout') return '超时结束，得分 ' + st.score;
    return '得分 ' + st.score + ' · 砖块 ' + popcount(st.bricks_alive);
  }

  function popcount(n) {
    var c = 0;
    while (n) { n &= n - 1; c++; }
    return c;
  }

  function updateHud() {
    if (!state) return;
    hud.textContent = statusText(state);
  }

  function draw() {
    var W = canvas.width, H = canvas.height;
    var s = SCALE;
    ctx.fillStyle = '#0f1226';
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#1e293b';
    ctx.fillRect(0, 0, W, 1);

    if (!state) return;
    var g = cfg.game;
    var rowColors = ['#3b82f6', '#22c55e', '#f97316', '#ef4444', '#a855f7'];
    var total = g.brick_rows * g.brick_cols;
    for (var i = 0; i < total; i++) {
      if (!((state.bricks_alive >>> i) & 1)) continue;
      var row = Math.floor(i / g.brick_cols);
      var col = i % g.brick_cols;
      var x = (g.brick_left + col * (g.brick_width + g.brick_gap_x)) * s;
      var y = (g.brick_top + row * (g.brick_height + g.brick_gap_y)) * s;
      ctx.fillStyle = rowColors[row % rowColors.length];
      ctx.fillRect(x, y, g.brick_width * s, g.brick_height * s);
      if ((state.bricks_tough >>> i) & 1) {
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1;
        ctx.strokeRect(x + 0.5, y + 0.5, g.brick_width * s - 1, g.brick_height * s - 1);
      }
    }

    ctx.fillStyle = '#e2e8f0';
    ctx.fillRect((state.paddle - g.paddle_width / 2) * s, g.paddle_y * s, g.paddle_width * s, g.paddle_height * s);

    ctx.fillStyle = '#facc15';
    ctx.beginPath();
    ctx.arc(state.ball[0] * s, state.ball[1] * s, g.ball_radius * s, 0, Math.PI * 2);
    ctx.fill();

    if (state.status === 'win') { ctx.fillStyle = '#22c55e'; ctx.fillRect(0, H - 6, W, 6); }
    else if (state.status === 'lose' || state.status === 'timeout') { ctx.fillStyle = '#ef4444'; ctx.fillRect(0, H - 6, W, 6); }
  }

  function readInput() {
    if (keyLeft && !keyRight) return -1;
    if (keyRight && !keyLeft) return 1;
    if (autopilot && session) {
      return BF.autopilotInput(session, cfg.trajectory.autopilot_offsets, cfg.game.paddle_deadzone);
    }
    if (pointerTarget !== null && session) {
      var delta = pointerTarget - session.paddle_x;
      if (Math.abs(delta) <= cfg.game.paddle_deadzone) return 0;
      return delta > 0 ? 1 : -1;
    }
    return 0;
  }

  function tick(ts) {
    if (!lastTs) lastTs = ts;
    var elapsed = Math.min(0.25, (ts - lastTs) / 1000);
    lastTs = ts;

    if (mode === 'live' && session && !session.ended) {
      accumulator += elapsed;
      var dt = 1.0 / cfg.game.fps;
      var maxSteps = 6;
      while (accumulator >= dt && maxSteps-- > 0) {
        accumulator -= dt;
        session.ApplyInput(readInput());
        session.OnFrame(dt);
        if (session.ended) break;
      }
      state = session.resultState();
      updateHud();
      if (session.ended) {
        mode = 'idle';
        overlay.hidden = false;
        overlay.querySelector('h1').textContent = session.status === 'win' ? '通关！' : '游戏结束';
        overlay.querySelector('p').innerHTML = statusText(state) + '<br>结束原因：' + session.end_reason;
        document.getElementById('btn-start').textContent = '再来一局';
      }
    } else if (mode === 'replay' && replayEvents) {
      accumulator += elapsed;
      var rdt = 1.0 / cfg.game.fps;
      while (accumulator >= rdt && replayIndex < replayEvents.length) {
        accumulator -= rdt;
        state = replayEvents[replayIndex].result_state;
        replayIndex++;
      }
      updateHud();
      if (replayIndex >= replayEvents.length) {
        mode = 'idle';
        overlay.hidden = false;
        overlay.querySelector('h1').textContent = '回放结束';
        overlay.querySelector('p').innerHTML = 'run-001 · ' + replayEvents.length + ' 帧 · ' + statusText(state);
        document.getElementById('btn-start').textContent = '开始游戏';
      }
    }
    draw();
    requestAnimationFrame(tick);
  }

  function startLive() {
    state = null;
    replayEvents = null;
    newSession();
    updateHud();
  }

  function startReplay() {
    var url = '../trajectory/events.jsonl';
    overlay.querySelector('p').textContent = '加载轨迹中…';
    fetch(url).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(function (text) {
      var events = text.split('\n').filter(function (l) { return l.trim(); }).map(JSON.parse);
      if (!events.length) throw new Error('空轨迹');
      replayEvents = events;
      replayIndex = 1;
      accumulator = 0;
      state = events[0].result_state;
      mode = 'replay';
      overlay.hidden = true;
      updateHud();
    }).catch(function (err) {
      overlay.querySelector('p').textContent = '回放加载失败：' + err.message + '（请用 python3 -m http.server 8000 在仓库根目录启动）';
    });
  }

  document.getElementById('btn-start').addEventListener('click', startLive);
  document.getElementById('btn-replay').addEventListener('click', startReplay);
  document.getElementById('btn-restart').addEventListener('click', function () {
    if (mode === 'replay') { startReplay(); } else { startLive(); }
  });
  document.getElementById('btn-pause').addEventListener('click', function () {
    if (mode === 'live') { mode = 'paused'; this.textContent = '继续'; }
    else if (mode === 'paused') { mode = 'live'; lastTs = 0; this.textContent = '暂停'; }
  });
  document.getElementById('btn-auto').addEventListener('click', function () {
    autopilot = !autopilot;
    this.textContent = autopilot ? '手动控制' : '自动演示';
  });

  canvas.addEventListener('pointerdown', function (ev) {
    pointerTarget = (ev.clientX - canvas.getBoundingClientRect().left) / canvas.getBoundingClientRect().width * cfg.game.width;
    canvas.setPointerCapture(ev.pointerId);
  });
  canvas.addEventListener('pointermove', function (ev) {
    if (ev.buttons || pointerTarget !== null) {
      pointerTarget = (ev.clientX - canvas.getBoundingClientRect().left) / canvas.getBoundingClientRect().width * cfg.game.width;
    }
  });
  canvas.addEventListener('pointerup', function () { pointerTarget = null; });
  canvas.addEventListener('pointercancel', function () { pointerTarget = null; });
  window.addEventListener('keydown', function (ev) {
    if (ev.key === 'ArrowLeft' || ev.key === 'a' || ev.key === 'A') keyLeft = true;
    if (ev.key === 'ArrowRight' || ev.key === 'd' || ev.key === 'D') keyRight = true;
  });
  window.addEventListener('keyup', function (ev) {
    if (ev.key === 'ArrowLeft' || ev.key === 'a' || ev.key === 'A') keyLeft = false;
    if (ev.key === 'ArrowRight' || ev.key === 'd' || ev.key === 'D') keyRight = false;
  });

  metaEl.textContent = 'seed ' + cfg.trajectory.seed + ' · ' + cfg.game.width + 'x' + cfg.game.height + ' · ' + cfg.game.fps + ' fps';
  draw();
  requestAnimationFrame(tick);
})();
