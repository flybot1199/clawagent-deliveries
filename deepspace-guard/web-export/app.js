/* Deep Space Guard - HTML5 canvas runtime (mobile touch controls).
 * Config is fetched from ../config/game_config.json (override with ?config= URL).
 * Serve this folder over HTTP, e.g.:
 *   python3 -m http.server 8080 --directory deepspace-guard/web-export
 *   open http://127.0.0.1:8080/index.html
 */
(function () {
  'use strict';

  var canvas = document.getElementById('game');
  var ctx = canvas.getContext('2d');
  var errorBox = document.getElementById('error');

  function showError(msg) {
    errorBox.textContent = msg;
    errorBox.style.display = 'block';
  }

  function configUrl() {
    var params = new URLSearchParams(window.location.search);
    return params.get('config') || '../config/game_config.json';
  }

  function applyEnvOverrides(cfg, env) {
    var overrides = cfg.env_overrides || {};
    Object.keys(overrides).forEach(function (name) {
      if (env[name] === undefined || env[name] === '') return;
      var parts = overrides[name].split('.');
      var node = cfg;
      for (var i = 0; i < parts.length - 1; i++) node = node[parts[i]];
      var key = parts[parts.length - 1];
      var cur = node[key];
      if (typeof cur === 'number') node[key] = Number(env[name]);
      else node[key] = env[name];
    });
    return cfg;
  }

  fetch(configUrl())
    .then(function (resp) {
      if (!resp.ok) throw new Error('HTTP ' + resp.status + ' for ' + configUrl());
      return resp.json();
    })
    .then(function (cfg) {
      if (window.DSG_ENV) applyEnvOverrides(cfg, window.DSG_ENV);
      start(cfg);
    })
    .catch(function (err) {
      showError('Failed to load game config: ' + err.message + '\nServe deepspace-guard/web-export over HTTP.');
    });

  function start(cfg) {
    var engine = new window.DeepSpaceGuard.Engine(cfg);
    var frameIndex = 0;
    var pending = null;
    var width = cfg.playfield.width;
    var height = cfg.playfield.height;

    function toPlayfield(clientX, clientY) {
      var rect = canvas.getBoundingClientRect();
      return {
        x: (clientX - rect.left) / rect.width * width,
        y: (clientY - rect.top) / rect.height * height
      };
    }

    function onDown(clientX, clientY) {
      var p = toPlayfield(clientX, clientY);
      if (engine.scene === 'menu' || engine.scene === 'end') {
        pending = { type: 'tap', x: p.x, y: p.y };
      } else {
        pending = { type: 'touch', x: p.x, y: p.y };
      }
    }

    function onMove(clientX, clientY) {
      var p = toPlayfield(clientX, clientY);
      if (engine.scene === 'main' || engine.scene === 'boss') {
        pending = { type: 'touch', x: p.x, y: p.y };
      }
    }

    canvas.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      if (canvas.setPointerCapture) canvas.setPointerCapture(e.pointerId);
      onDown(e.clientX, e.clientY);
    });
    canvas.addEventListener('pointermove', function (e) {
      e.preventDefault();
      if (e.buttons) onMove(e.clientX, e.clientY);
    });
    canvas.addEventListener('pointerup', function (e) { e.preventDefault(); });
    canvas.addEventListener('pointercancel', function (e) { e.preventDefault(); });

    function buttonRect(key) {
      var b = cfg.touch[key];
      return { x: b.x, y: b.y, w: b.w, h: b.h };
    }

    function drawButton(key, label, pulse) {
      var b = buttonRect(key);
      ctx.save();
      ctx.strokeStyle = '#6eaaff';
      ctx.lineWidth = 3;
      ctx.fillStyle = pulse ? 'rgba(110,170,255,0.25)' : 'rgba(110,170,255,0.08)';
      ctx.fillRect(b.x, b.y, b.w, b.h);
      ctx.strokeRect(b.x + 1.5, b.y + 1.5, b.w - 3, b.h - 3);
      ctx.fillStyle = '#dce8ff';
      ctx.font = 'bold 22px sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(label, b.x + b.w / 2, b.y + b.h / 2);
      ctx.restore();
    }

    function draw() {
      ctx.fillStyle = engine.scene === 'menu' ? '#0c102c'
        : engine.scene === 'boss' ? '#1e0816'
        : engine.scene === 'end' ? (engine.resultState === 'victory' ? '#081e16' : '#220a0a')
        : '#080a18';
      ctx.fillRect(0, 0, width, height);

      ctx.fillStyle = '#465078';
      for (var i = 0; i < 12; i++) {
        if ((frameIndex + i * 7) % 5 !== 0) {
          ctx.fillRect((i * 53 + 17) % width, (i * 97 + 31) % height, 2, 2);
        }
      }

      for (var j = 0; j < engine.bullets.length; j++) {
        var b = engine.bullets[j];
        ctx.fillStyle = b.kind === 'boss' ? '#ff5ac8' : '#ff5a50';
        ctx.beginPath();
        ctx.arc(b.x, b.y, cfg.bullet.radius, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.fillStyle = '#50dcff';
      ctx.beginPath();
      ctx.arc(engine.playerX, engine.playerY, cfg.player.radius, 0, Math.PI * 2);
      ctx.fill();

      var hpRatio = Math.max(0, Math.min(1, engine.hp / cfg.player.max_hp));
      ctx.fillStyle = '#282c3c';
      ctx.fillRect(12, 12, 140, 12);
      ctx.fillStyle = engine.hp * 2 <= cfg.player.max_hp ? '#f05a5a' : '#50e678';
      ctx.fillRect(12, 12, 140 * hpRatio, 12);

      ctx.fillStyle = '#aab4d4';
      ctx.font = '14px sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.fillText('WAVE ' + engine.wave + '  SCORE ' + engine.score, 12, 32);

      if (engine.scene === 'menu') {
        ctx.fillStyle = '#e6eeff';
        ctx.font = 'bold 30px sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText('DEEP SPACE GUARD', width / 2, 240);
        ctx.font = '16px sans-serif';
        ctx.fillStyle = '#aab4d4';
        ctx.fillText('Drag to dodge. Survive.', width / 2, 290);
        drawButton('start_button', 'START', Math.floor(frameIndex / 20) % 2 === 0);
      } else if (engine.scene === 'end') {
        ctx.fillStyle = engine.resultState === 'victory' ? '#50e678' : '#f05a5a';
        ctx.font = 'bold 40px sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(engine.resultState === 'victory' ? 'VICTORY' : 'DEFEAT', width / 2, 260);
        ctx.strokeStyle = engine.resultState === 'victory' ? '#50e678' : '#f05a5a';
        ctx.lineWidth = 6;
        ctx.strokeRect(3, 3, width - 6, height - 6);
        drawButton('retry_button', 'RETRY', Math.floor(frameIndex / 20) % 2 === 0);
      }
    }

    var last = performance.now();
    var acc = 0;
    var stepSec = 1 / cfg.timing.fps;
    function loop(now) {
      acc += Math.min((now - last) / 1000, 0.1);
      last = now;
      while (acc >= stepSec) {
        var ev = pending;
        pending = null;
        engine.step(frameIndex, ev);
        frameIndex += 1;
        acc -= stepSec;
      }
      draw();
      window.requestAnimationFrame(loop);
    }
    window.requestAnimationFrame(loop);
    window.__DSG__ = { engine: engine };
  }
})();
