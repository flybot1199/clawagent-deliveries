import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function assertPortFree(port, host = '127.0.0.1') {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', (error) => {
      reject(new Error(`port ${host}:${port} is not available: ${error.code || error.message}`));
    });
    server.once('listening', () => {
      server.close(() => resolve());
    });
    server.listen(port, host);
  });
}

async function waitForHttp(url, timeoutMs = 15000) {
  const started = Date.now();
  let lastError = null;
  while (Date.now() - started < timeoutMs) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(1000) });
      if (response.status === 200) {
        return { ms: Date.now() - started };
      }
      lastError = new Error(`HTTP ${response.status}`);
    } catch (error) {
      lastError = error;
    }
    await sleep(80);
  }
  throw new Error(`timeout waiting for ${url}: ${lastError?.message || 'unknown error'}`);
}

function stopChild(child) {
  return new Promise((resolve) => {
    if (!child || child.exitCode !== null || child.signalCode !== null) {
      resolve();
      return;
    }
    const timer = setTimeout(() => {
      try {
        child.kill('SIGKILL');
      } catch {
        // ignore
      }
      resolve();
    }, 3000);
    child.once('exit', () => {
      clearTimeout(timer);
      resolve();
    });
    try {
      child.kill('SIGTERM');
    } catch {
      clearTimeout(timer);
      resolve();
    }
  });
}

export async function startStack({ workspace, webPort = 8081, apiPort = 3001 } = {}) {
  if (!workspace) {
    throw new Error('workspace path is required');
  }
  workspace = path.resolve(workspace);
  const appRoot = path.join(workspace, 'app');
  const templatePath = path.join(workspace, 'nginx', 'nginx.conf.template');
  const runDir = mkdtempSync(path.join(os.tmpdir(), 'xplat-stack-'));
  for (const sub of ['body', 'proxy', 'fastcgi', 'uwsgi', 'scgi']) {
    mkdirSync(path.join(runDir, sub), { recursive: true });
  }

  await assertPortFree(apiPort);
  await assertPortFree(webPort);

  const template = readFileSync(templatePath, 'utf8');
  const conf = template
    .replaceAll('__RUN_DIR__', runDir)
    .replaceAll('__APP_ROOT__', appRoot)
    .replaceAll('__WEB_PORT__', String(webPort))
    .replaceAll('__API_PORT__', String(apiPort));
  const confPath = path.join(runDir, 'nginx.conf');
  writeFileSync(confPath, conf);

  const apiLog = path.join(runDir, 'api.log');
  const nginxOut = path.join(runDir, 'nginx.stdout.log');
  const apiOutFd = await import('node:fs').then((fs) => fs.openSync(apiLog, 'a'));
  const nginxOutFd = await import('node:fs').then((fs) => fs.openSync(nginxOut, 'a'));

  const apiChild = spawn(process.execPath, [path.join(workspace, 'dev-server.mjs')], {
    cwd: workspace,
    env: { ...process.env, PORT: String(apiPort), HOST: '127.0.0.1' },
    stdio: ['ignore', apiOutFd, apiOutFd],
  });

  let nginxChild = null;
  const stop = async () => {
    await stopChild(nginxChild);
    await stopChild(apiChild);
    try {
      rmSync(runDir, { recursive: true, force: true });
    } catch {
      // ignore cleanup errors
    }
  };

  try {
    const apiTiming = await waitForHttp(`http://127.0.0.1:${apiPort}/api/health`, 15000);
    nginxChild = spawn(
      'nginx',
      ['-p', runDir, '-c', confPath, '-g', 'daemon off;'],
      { cwd: runDir, stdio: ['ignore', nginxOutFd, nginxOutFd] },
    );
    const webTiming = await waitForHttp(`http://127.0.0.1:${webPort}/api/health`, 15000);
    return {
      workspace,
      webPort,
      apiPort,
      runDir,
      baseUrl: `http://127.0.0.1:${webPort}`,
      apiBaseUrl: `http://127.0.0.1:${apiPort}`,
      timings: { apiReadyMs: apiTiming.ms, webReadyMs: webTiming.ms },
      stop,
    };
  } catch (error) {
    await stop();
    let detail = '';
    try {
      detail += '\n--- api.log ---\n' + readFileSync(apiLog, 'utf8');
      detail += '\n--- nginx.stdout.log ---\n' + readFileSync(nginxOut, 'utf8');
      detail += '\n--- nginx error.log ---\n' + readFileSync(path.join(runDir, 'error.log'), 'utf8');
    } catch {
      // ignore log read errors
    }
    throw new Error(`${error.message}${detail}`);
  }
}
