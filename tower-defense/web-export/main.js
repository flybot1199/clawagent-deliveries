/* main.js — browser wiring for the isomorphic HTML5 build.
 * Serves two modes over the same engine:
 *   1) live play (canvas + mouse/keyboard input via Session.QueueInput)
 *   2) trajectory replay (events.jsonl frame-accurate playback of 画面·操作·结果)
 */
(function () {
  'use strict';

  const Engine = window.TowerDefenseEngine;
  const LOGICAL_W = 192;
  const LOGICAL_H = 144;
  const VIEW_SCALE = 4;
  const MARGIN_X = 32;
  const MARGIN_Y = 24;
  const CELL_PX = 16;

  const canvas = document.getElementById('game-canvas');
  const ctx = canvas.getContext('2d');
  ctx.imageSmoothingEnabled = false;

  const sceneSelect = document.getElementById('scene-select');
  const seedInput = document.getElementById('seed-input');
  const liveStatus = document.getElementById('live-status');
  const frameJson = document.getElementById('frame-json');
  const replaySlider = document.getElementById('replay-slider');
  const replayInfo = document.getElementById('replay-info');

  let config = null;
  let versionSha = '000000000000';
  let session = null;
  let lastEvent = null;
  let selectedTower = 'arrow';
  let paused = false;
  let accumulatorMs = 0;
  let lastTimestamp = null;

  let replay = null;
  let replayIndex = 0;
  let replayPlaying = false;
  let replayAccumulatorMs = 0;
  let replayLastTimestamp = null;

  const images = {};
  const IMAGE_NAMES = ['tile_ground', 'tower_arrow', 'tower_cannon', 'tower_frost',
    'enemy_grunt', 'enemy_runner', 'enemy_tank', 'base_core'];

  function loadImages() {
    const jobs = IMAGE_NAMES.map(function (name) {
      return new Promise(function (resolve) {
        const img = new Image();
        img.onload = function () { images[name] = img; resolve(); };
        img.onerror = function () { resolve(); };
        img.src = '../assets/' + name + '.png';
      });
    });
    return Promise.all(jobs);
  }

  function getPath(sceneName) {
    const scene = config.scenes[sceneName];
    return Engine.buildPath(scene.path, config.cell_steps);
  }

  function drawGrid(sceneName, state) {
    const cols = config.grid_cols;
    const rows = config.grid_rows;
    const path = getPath(sceneName);
    ctx.save();
    ctx.setTransform(VIEW_SCALE, 0, 0, VIEW_SCALE, 0, 0);
    ctx.fillStyle = '#14171e';
    ctx.fillRect(0, 0, LOGICAL_W, LOGICAL_H);
    for (let cy = 0; cy < rows; cy++) {
      for (let cx = 0; cx < cols; cx++) {
        const x = MARGIN_X + cx * CELL_PX;
        const y = MARGIN_Y + cy * CELL_PX;
        const isPath = !!path.pathCells[cx + ',' + cy];
        if (!isPath && images.tile_ground) {
          ctx.drawImage(images.tile_ground, x, y, CELL_PX, CELL_PX);
        } else {
          ctx.fillStyle = isPath ? '#524737' : '#293328';
          ctx.fillRect(x, y, CELL_PX, CELL_PX);
        }
      }
    }
    if (state) {
      const scene = config.scenes[sceneName];
      const waypoints = scene.path;
      const last = waypoints[waypoints.length - 1];
      const bx = MARGIN_X + last[0] * CELL_PX;
      const by = MARGIN_Y + last[1] * CELL_PX;
      if (images.base_core) {
        ctx.drawImage(images.base_core, bx, by, CELL_PX, CELL_PX);
      } else {
        ctx.fillStyle = '#3aa0e8';
        ctx.fillRect(bx, by, CELL_PX, CELL_PX);
      }
      state.towers.forEach(function (t) {
        const tx = MARGIN_X + t[2] * CELL_PX;
        const ty = MARGIN_Y + t[3] * CELL_PX;
        const img = images['tower_' + t[1]];
        if (img) {
          ctx.drawImage(img, tx, ty, CELL_PX, CELL_PX);
        } else {
          ctx.fillStyle = '#e8c84a';
          ctx.fillRect(tx + 2, ty + 2, CELL_PX - 4, CELL_PX - 4);
        }
      });
      const sprites = ['enemy_grunt', 'enemy_runner', 'enemy_tank'];
      state.enemies.forEach(function (e) {
        const pos = Engine.pathPosition(path, e[2]);
        const px = MARGIN_X + (pos[0] / config.cell_steps) * CELL_PX;
        const py = MARGIN_Y + (pos[1] / config.cell_steps) * CELL_PX;
        const img = images[sprites[e[0] % 3]];
        if (img) {
          ctx.drawImage(img, px - CELL_PX / 2, py - CELL_PX / 2, CELL_PX, CELL_PX);
        } else {
          ctx.fillStyle = '#e85a4a';
          ctx.fillRect(px - 5, py - 5, 10, 10);
        }
      });
      ctx.fillStyle = '#e6eefc';
      ctx.font = '6px sans-serif';
      ctx.fillText(
        'wave ' + state.wave + '/' + config.max_waves + '  hp ' + state.base_hp +
        '  gold ' + state.gold + '  score ' + state.score + '  tower ' + selectedTower,
        4, 12
      );
      ctx.fillStyle = '#9fb3d1';
      ctx.fillText('fx: ' + (state.fx.length ? state.fx.join(',') : '-'), 4, 20);
    }
    ctx.restore();
  }

  function renderLastEvent() {
    if (!lastEvent) {
      drawGrid(config.default_scene, null);
      return;
    }
    drawGrid(lastEvent.scene_name, lastEvent.state);
    frameJson.textContent = JSON.stringify(lastEvent, null, 2);
  }

  function updateLiveStatus() {
    if (!session) {
      liveStatus.textContent = '未开始';
      return;
    }
    const s = session.Summary();
    liveStatus.textContent =
      'scene=' + s.scene_name + ' seed=' + s.seed + ' frames=' + s.frame_count +
      ' wave=' + (lastEvent ? lastEvent.state.wave : 0) + '/' + s.max_waves +
      ' base_hp=' + s.final_base_hp + ' score=' + s.final_score +
      ' end=' + (s.end_reason || 'running') + (paused ? ' [PAUSED]' : '');
  }

  function startLive() {
    const sceneName = sceneSelect.value;
    const seed = parseInt(seedInput.value, 10) || config.seed_default;
    session = new Engine.Session({
      config: config,
      sceneName: sceneName,
      seed: seed,
      versionSha: versionSha,
      inputPlan: { actions: [] },
      env: {}
    });
    session.RunSession(seed);
    lastEvent = null;
    paused = false;
    accumulatorMs = 0;
    lastTimestamp = null;
    renderLastEvent();
    updateLiveStatus();
  }

  function liveLoop(timestamp) {
    if (lastTimestamp === null) lastTimestamp = timestamp;
    const deltaMs = Math.min(timestamp - lastTimestamp, 100);
    lastTimestamp = timestamp;
    if (session && !paused && !session.ended) {
      const tickMs = 1000 / session.config.tick_rate_hz;
      accumulatorMs += deltaMs;
      while (accumulatorMs >= tickMs && !session.ended) {
        lastEvent = session.OnFrame(tickMs / 1000);
        accumulatorMs -= tickMs;
      }
      renderLastEvent();
      updateLiveStatus();
    }
    requestAnimationFrame(liveLoop);
  }

  function replayLoop(timestamp) {
    if (!replay) return;
    if (replayLastTimestamp === null) replayLastTimestamp = timestamp;
    const deltaMs = Math.min(timestamp - replayLastTimestamp, 100);
    replayLastTimestamp = timestamp;
    if (replayPlaying && replay.events.length > 0) {
      const tickMs = 1000 / replay.tickRate;
      replayAccumulatorMs += deltaMs;
      while (replayAccumulatorMs >= tickMs) {
        replayAccumulatorMs -= tickMs;
        if (replayIndex < replay.events.length - 1) {
          replayIndex += 1;
        } else {
          replayPlaying = false;
          break;
        }
      }
      showReplayFrame();
    }
    requestAnimationFrame(replayLoop);
  }

  function showReplayFrame() {
    if (!replay) return;
    const event = replay.events[replayIndex];
    replaySlider.value = String(replayIndex);
    replayInfo.textContent = 'frame ' + event.frame + '  ts_ms ' + event.ts_ms +
      '  result=' + event.result_state + '  scene=' + event.scene_name +
      '  version=' + event.version_sha;
    lastEvent = event;
    renderLastEvent();
  }

  function loadReplay() {
    fetch('../trajectory/events.jsonl').then(function (resp) {
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      return resp.text();
    }).then(function (text) {
      const events = text.trim().split('\n').filter(Boolean).map(function (line) {
        return JSON.parse(line);
      });
      replay = { events: events, tickRate: config.tick_rate_hz };
      replayIndex = 0;
      replayPlaying = true;
      replayAccumulatorMs = 0;
      replayLastTimestamp = null;
      replaySlider.max = String(Math.max(0, events.length - 1));
      replaySlider.value = '0';
      showReplayFrame();
    }).catch(function (err) {
      replayInfo.textContent = '加载失败（需通过 HTTP 服务访问，见 README）: ' + err.message;
    });
  }

  function bindEvents() {
    document.getElementById('btn-start').addEventListener('click', startLive);
    document.getElementById('btn-pause').addEventListener('click', function () {
      paused = !paused;
      updateLiveStatus();
    });
    document.getElementById('btn-quit').addEventListener('click', function () {
      if (session && !session.ended) session.QueueInput({ action: 'quit' });
    });
    document.querySelectorAll('#tower-buttons button').forEach(function (btn) {
      btn.addEventListener('click', function () {
        selectedTower = btn.getAttribute('data-tower');
        document.querySelectorAll('#tower-buttons button').forEach(function (b) {
          b.classList.toggle('active', b === btn);
        });
      });
    });
    canvas.addEventListener('click', function (ev) {
      if (!session || session.ended) return;
      const rect = canvas.getBoundingClientRect();
      const logicalX = (ev.clientX - rect.left) * (canvas.width / rect.width) / VIEW_SCALE;
      const logicalY = (ev.clientY - rect.top) * (canvas.height / rect.height) / VIEW_SCALE;
      const cx = Math.floor((logicalX - MARGIN_X) / CELL_PX);
      const cy = Math.floor((logicalY - MARGIN_Y) / CELL_PX);
      session.QueueInput({ action: 'build', tower: selectedTower, cell: [cx, cy] });
    });
    window.addEventListener('keydown', function (ev) {
      if (ev.key === '1') selectedTower = 'arrow';
      else if (ev.key === '2') selectedTower = 'cannon';
      else if (ev.key === '3') selectedTower = 'frost';
      else if (ev.key === 'q' || ev.key === 'Q') {
        if (session && !session.ended) session.QueueInput({ action: 'quit' });
      } else if (ev.key === 'r' || ev.key === 'R') startLive();
      else if (ev.key === ' ') paused = !paused;
      updateLiveStatus();
    });
    document.getElementById('btn-replay').addEventListener('click', loadReplay);
    document.getElementById('btn-replay-play').addEventListener('click', function () {
      if (!replay) return;
      replayPlaying = !replayPlaying;
      replayLastTimestamp = null;
    });
    replaySlider.addEventListener('input', function () {
      if (!replay) return;
      replayPlaying = false;
      replayIndex = parseInt(replaySlider.value, 10) || 0;
      showReplayFrame();
    });
  }

  function boot() {
    const configPromise = fetch('../config/game_config.json').then(function (r) { return r.json(); });
    const versionPromise = fetch('../version.json').then(function (r) { return r.ok ? r.json() : { version_sha: '000000000000' }; }).catch(function () { return { version_sha: '000000000000' }; });
    Promise.all([configPromise, versionPromise, loadImages()]).then(function (results) {
      config = results[0];
      versionSha = results[1].version_sha || '000000000000';
      Object.keys(config.scenes).forEach(function (name) {
        const opt = document.createElement('option');
        opt.value = name;
        opt.textContent = name + ' · ' + config.scenes[name].title;
        sceneSelect.appendChild(opt);
      });
      sceneSelect.value = config.default_scene;
      seedInput.value = String(config.seed_default);
      bindEvents();
      drawGrid(config.default_scene, null);
      startLive();
      requestAnimationFrame(liveLoop);
      requestAnimationFrame(replayLoop);
    }).catch(function (err) {
      liveStatus.textContent = '初始化失败: ' + err.message;
    });
  }

  boot();
})();
