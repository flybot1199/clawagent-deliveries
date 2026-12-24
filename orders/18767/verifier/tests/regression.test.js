import { afterEach, describe, expect, it } from 'vitest';
import { ROOMS, SEED_BOOKINGS, addDaysISO, api, booking, startServer } from '../support/harness.js';

let servers = [];

async function launch(options) {
  const server = await startServer(options);
  servers.push(server);
  return server;
}

afterEach(async () => {
  while (servers.length > 0) {
    await servers.pop().stop();
  }
});

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0 ? (sorted[mid - 1] + sorted[mid]) / 2 : sorted[mid];
}

describe('回归：独立启动与基础流程', () => {
  it('独立进程通过 PORT=0 启动并暴露随机端口，健康检查返回 ok', async () => {
    const server = await launch();
    const match = /^http:\/\/127\.0\.0\.1:(\d+)$/.exec(server.baseUrl);
    expect(match, server.baseUrl).not.toBeNull();
    expect(Number(match[1])).toBeGreaterThan(0);

    const res = await api(server.baseUrl, '/api/health');
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ status: 'ok' });
  });

  it('服务读取 DATA_DIR 中的独立夹具数据，而非硬编码工作区种子', async () => {
    const server = await launch();
    const rooms = await api(server.baseUrl, '/api/rooms');
    expect(rooms.status).toBe(200);
    expect(rooms.body.map((room) => room.name).sort()).toEqual(
      ROOMS.map((room) => room.name).sort(),
    );
    expect(rooms.body.map((room) => room.id)).not.toContain('r1');

    const bookings = await api(server.baseUrl, '/api/bookings?date=2026-05-10');
    expect(bookings.status).toBe(200);
    expect(bookings.body.map((item) => item.id).sort()).toEqual(
      SEED_BOOKINGS.map((item) => item.id).sort(),
    );
  });

  it('基础创建、查询与错误响应格式保持可用', async () => {
    const server = await launch();
    const created = await api(server.baseUrl, '/api/bookings', {
      method: 'POST',
      body: booking({ date: '2026-06-20', start: '09:00', end: '10:00' }),
    });
    expect(created.status).toBe(201);
    expect(created.body.status).toBe('confirmed');

    const list = await api(server.baseUrl, '/api/bookings?date=2026-06-20');
    expect(list.status).toBe(200);
    expect(list.body).toHaveLength(1);
    expect(list.body[0].id).toBe(created.body.id);

    const badRequest = await api(server.baseUrl, '/api/bookings', {
      method: 'POST',
      body: booking({ title: '' }),
    });
    expect(badRequest.status).toBe(400);
    expect(typeof badRequest.body.error).toBe('string');
  });

  it('批量数据（2000 条预订）下列表查询、可用性查询与冲突校验耗时稳定', async () => {
    const slots = [
      ['08:00', '09:00'],
      ['09:00', '10:00'],
      ['10:00', '11:00'],
      ['11:00', '12:00'],
      ['12:00', '13:00'],
    ];
    const startDate = '2026-07-01';
    const days = 100;
    const seeded = [];
    let seq = 0;
    for (let day = 0; day < days; day += 1) {
      const date = addDaysISO(startDate, day);
      for (const room of ROOMS) {
        for (const [start, end] of slots) {
          seq += 1;
          seeded.push({
            id: `p${seq}`,
            roomId: room.id,
            title: `批量预订-${seq}`,
            organizer: '批量测试员',
            date,
            start,
            end,
            attendees: Math.min(room.capacity, 2),
            status: 'confirmed',
            createdAt: '2026-06-01T00:00:00.000Z',
          });
        }
      }
    }
    expect(seeded).toHaveLength(2000);

    const server = await launch({ bookings: seeded });
    const req = (pathname, options) => api(server.baseUrl, pathname, options);
    const rounds = 5;

    const allListTimes = [];
    for (let i = 0; i < rounds; i += 1) {
      const started = performance.now();
      const res = await req('/api/bookings');
      allListTimes.push(performance.now() - started);
      expect(res.status).toBe(200);
      expect(res.body).toHaveLength(2000);
    }

    const middleDay = addDaysISO(startDate, 50);
    const filteredTimes = [];
    for (let i = 0; i < rounds; i += 1) {
      const started = performance.now();
      const res = await req(`/api/bookings?date=${middleDay}&status=confirmed`);
      filteredTimes.push(performance.now() - started);
      expect(res.status).toBe(200);
      expect(res.body).toHaveLength(ROOMS.length * slots.length);
    }

    const availabilityTimes = [];
    for (let i = 0; i < rounds; i += 1) {
      const started = performance.now();
      const res = await req(`/api/rooms?date=${middleDay}&start=15:00&end=16:00`);
      availabilityTimes.push(performance.now() - started);
      expect(res.status).toBe(200);
      expect(res.body).toHaveLength(ROOMS.length);
    }

    const conflictTimes = [];
    for (let i = 0; i < rounds; i += 1) {
      const started = performance.now();
      const res = await req('/api/bookings', {
        method: 'POST',
        body: booking({
          roomId: 'alpha',
          date: middleDay,
          start: '10:30',
          end: '11:30',
          attendees: 2,
        }),
      });
      conflictTimes.push(performance.now() - started);
      expect(res.status).toBe(409);
    }

    const stats = {
      listAllMedianMs: Number(median(allListTimes).toFixed(2)),
      listFilteredMedianMs: Number(median(filteredTimes).toFixed(2)),
      availabilityMedianMs: Number(median(availabilityTimes).toFixed(2)),
      conflictMedianMs: Number(median(conflictTimes).toFixed(2)),
    };
    console.log(
      `[perf] 2000条预订 5轮中位数(ms): listAll=${stats.listAllMedianMs} ` +
        `listFiltered=${stats.listFilteredMedianMs} availability=${stats.availabilityMedianMs} ` +
        `conflict=${stats.conflictMedianMs}`,
    );

    expect(stats.listAllMedianMs).toBeLessThan(500);
    expect(stats.listFilteredMedianMs).toBeLessThan(200);
    expect(stats.availabilityMedianMs).toBeLessThan(200);
    expect(stats.conflictMedianMs).toBeLessThan(200);
  });
});
