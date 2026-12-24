import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));

// 验证目录布局：<root>/__verifier__/support/harness.js，应用位于 <root>/server 与 <root>/web
export const PROJECT_ROOT = path.resolve(here, '../..');

// 独立于工作区种子数据的隐藏夹具（id / 名称 / 容量均不同，且文件顺序故意不按容量排序）。
export const ROOMS = [
  { id: 'gamma', name: '远山厅', capacity: 10, floor: 3, equipment: ['video', 'whiteboard'] },
  { id: 'alpha', name: '星河厅', capacity: 4, floor: 1, equipment: ['projector', 'whiteboard'] },
  { id: 'delta', name: '长风厅', capacity: 12, floor: 4, equipment: ['projector', 'video', 'whiteboard'] },
  { id: 'beta', name: '云帆厅', capacity: 6, floor: 2, equipment: ['projector'] },
];

export const SEED_BOOKINGS = [
  {
    id: 'h1',
    roomId: 'alpha',
    title: '隐藏夹具-已确认',
    organizer: '甲',
    date: '2026-05-10',
    start: '10:00',
    end: '11:00',
    attendees: 4,
    status: 'confirmed',
    createdAt: '2026-05-01T00:00:00.000Z',
  },
  {
    id: 'h2',
    roomId: 'beta',
    title: '隐藏夹具-已取消',
    organizer: '乙',
    date: '2026-05-10',
    start: '10:00',
    end: '11:00',
    attendees: 3,
    status: 'cancelled',
    createdAt: '2026-05-01T00:00:01.000Z',
  },
  {
    id: 'h3',
    roomId: 'gamma',
    title: '隐藏夹具-下午',
    organizer: '丙',
    date: '2026-05-10',
    start: '14:00',
    end: '16:00',
    attendees: 8,
    status: 'confirmed',
    createdAt: '2026-05-01T00:00:02.000Z',
  },
];

export function booking(overrides = {}) {
  return {
    roomId: 'alpha',
    title: '验收预订',
    organizer: '验收员',
    date: '2026-06-20',
    start: '09:00',
    end: '10:00',
    attendees: 2,
    ...overrides,
  };
}

export function addDaysISO(startISO, days) {
  const [year, month, day] = startISO.split('-').map(Number);
  const date = new Date(Date.UTC(year, month - 1, day + days));
  const y = date.getUTCFullYear();
  const m = String(date.getUTCMonth() + 1).padStart(2, '0');
  const d = String(date.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

/**
 * 以独立子进程启动 `server/src/index.js`，通过 PORT=0 获取随机端口、DATA_DIR 注入隐藏夹具。
 */
export async function startServer({ rooms = ROOMS, bookings = SEED_BOOKINGS, env = {} } = {}) {
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'room-verifier-data-'));
  fs.writeFileSync(path.join(dataDir, 'rooms.json'), JSON.stringify(rooms, null, 2));
  fs.writeFileSync(path.join(dataDir, 'bookings.json'), JSON.stringify(bookings, null, 2));

  const entry = path.join(PROJECT_ROOT, 'server', 'src', 'index.js');
  const child = spawn(process.execPath, [entry], {
    cwd: PROJECT_ROOT,
    env: { ...process.env, PORT: '0', HOST: '127.0.0.1', DATA_DIR: dataDir, ...env },
    stdio: ['ignore', 'pipe', 'pipe'],
  });

  let stderr = '';
  child.stderr.on('data', (chunk) => {
    stderr += chunk.toString();
  });

  let baseUrl;
  try {
    baseUrl = await new Promise((resolve, reject) => {
      let stdout = '';
      const timer = setTimeout(() => {
        reject(new Error(`服务启动超时\nstdout: ${stdout}\nstderr: ${stderr}`));
      }, 8000);
      child.stdout.on('data', (chunk) => {
        stdout += chunk.toString();
        const match = /listening on (http:\/\/[^\s]+)/.exec(stdout);
        if (match) {
          clearTimeout(timer);
          resolve(match[1]);
        }
      });
      child.once('exit', (code) => {
        clearTimeout(timer);
        reject(new Error(`服务提前退出 code=${code}\nstdout: ${stdout}\nstderr: ${stderr}`));
      });
    });

    const deadline = Date.now() + 5000;
    let healthy = false;
    while (Date.now() < deadline) {
      try {
        const response = await fetch(`${baseUrl}/api/health`);
        if (response.ok) {
          healthy = true;
          break;
        }
      } catch {
        // 继续等待
      }
      await new Promise((resolve) => setTimeout(resolve, 25));
    }
    if (!healthy) {
      throw new Error(`健康检查未通过: ${baseUrl}`);
    }
  } catch (error) {
    child.kill('SIGKILL');
    fs.rmSync(dataDir, { recursive: true, force: true });
    throw error;
  }

  return {
    baseUrl,
    dataDir,
    child,
    async stop() {
      if (child.exitCode === null) {
        child.kill('SIGTERM');
        await Promise.race([
          new Promise((resolve) => child.once('exit', resolve)),
          new Promise((resolve) => setTimeout(resolve, 2000)),
        ]);
        if (child.exitCode === null) child.kill('SIGKILL');
      }
      fs.rmSync(dataDir, { recursive: true, force: true });
    },
  };
}

export async function api(baseUrl, pathname, { method = 'GET', body } = {}) {
  const response = await fetch(new URL(pathname, baseUrl), {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const text = await response.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = null;
  }
  return { status: response.status, body: json, text };
}
