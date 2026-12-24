import { describe, expect, it } from 'vitest';
import request from 'supertest';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createStore } from '../src/store.js';
import { createApp } from '../src/app.js';

const dataDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../data');

function makeApp() {
  return createApp(createStore(dataDir));
}

describe('会议室预订 API（基础回归）', () => {
  it('健康检查返回 ok', async () => {
    const res = await request(makeApp()).get('/api/health');
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ status: 'ok' });
  });

  it('返回种子会议室列表', async () => {
    const res = await request(makeApp()).get('/api/rooms');
    expect(res.status).toBe(200);
    expect(Array.isArray(res.body)).toBe(true);
    expect(res.body).toHaveLength(4);
    expect(res.body.map((room) => room.id)).toEqual(['r1', 'r2', 'r3', 'r4']);
    expect(res.body[0]).toMatchObject({ name: '松涛厅', capacity: 4 });
  });

  it('按日期返回已有预订', async () => {
    const res = await request(makeApp()).get('/api/bookings?date=2026-01-15');
    expect(res.status).toBe(200);
    expect(res.body.map((booking) => booking.id).sort()).toEqual(['b1', 'b2', 'b3']);
  });

  it('可以创建一条合法预订并在列表中查到', async () => {
    const app = makeApp();
    const created = await request(app).post('/api/bookings').send({
      roomId: 'r1',
      title: '新预订',
      organizer: '测试员',
      date: '2026-02-01',
      start: '09:00',
      end: '10:00',
      attendees: 2,
    });
    expect(created.status).toBe(201);
    expect(created.body).toMatchObject({
      roomId: 'r1',
      title: '新预订',
      status: 'confirmed',
      date: '2026-02-01',
    });
    expect(typeof created.body.id).toBe('string');

    const list = await request(app).get('/api/bookings?date=2026-02-01');
    expect(list.status).toBe(200);
    expect(list.body.map((booking) => booking.id)).toContain(created.body.id);
  });

  it('缺少标题时返回 400 与 error 文案', async () => {
    const res = await request(makeApp()).post('/api/bookings').send({
      roomId: 'r1',
      title: '   ',
      organizer: '测试员',
      date: '2026-02-02',
      start: '09:00',
      end: '10:00',
      attendees: 2,
    });
    expect(res.status).toBe(400);
    expect(typeof res.body.error).toBe('string');
    expect(res.body.error.length).toBeGreaterThan(0);
  });
});
