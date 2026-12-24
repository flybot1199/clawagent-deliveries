import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { api, booking, startServer } from '../support/harness.js';

let server;
let req;

beforeEach(async () => {
  server = await startServer();
  req = (pathname, options) => api(server.baseUrl, pathname, options);
});

afterEach(async () => {
  if (server) await server.stop();
  server = null;
});

describe('API 创建与时间冲突（半开区间 + 已取消不占用）', () => {
  it('相邻时段合法：前一预订结束即后一预订开始不算重叠', async () => {
    // 夹具：alpha 在 2026-05-10 10:00-11:00 已被 h1 占用
    const after = await req('/api/bookings', {
      method: 'POST',
      body: booking({ date: '2026-05-10', start: '11:00', end: '12:00' }),
    });
    expect(after.status).toBe(201);
    expect(after.body).toMatchObject({ start: '11:00', end: '12:00', status: 'confirmed' });

    const before = await req('/api/bookings', {
      method: 'POST',
      body: booking({ date: '2026-05-10', start: '09:00', end: '10:00' }),
    });
    expect(before.status).toBe(201);
  });

  it('部分重叠、包含、被包含与完全相同时段均返回 409 且 error 含“冲突”', async () => {
    const cases = [
      ['10:30', '11:30'], // 后半重叠
      ['09:30', '12:00'], // 包含已有预订
      ['10:15', '10:45'], // 被已有预订包含
      ['10:00', '11:00'], // 完全一致
    ];
    for (const [start, end] of cases) {
      const res = await req('/api/bookings', {
        method: 'POST',
        body: booking({ date: '2026-05-10', start, end }),
      });
      expect(res.status, `时段 ${start}-${end}`).toBe(409);
      expect(typeof res.body.error, `时段 ${start}-${end}`).toBe('string');
      expect(res.body.error, `时段 ${start}-${end}`).toContain('冲突');
    }
  });

  it('已取消的预订不占用时段（同会议室同日期同时段可创建）', async () => {
    // 夹具：beta 在 2026-05-10 10:00-11:00 的 h2 状态为 cancelled
    const res = await req('/api/bookings', {
      method: 'POST',
      body: booking({
        roomId: 'beta',
        date: '2026-05-10',
        start: '10:00',
        end: '11:00',
        attendees: 3,
      }),
    });
    expect(res.status).toBe(201);
    expect(res.body.status).toBe('confirmed');
  });

  it('已确认预订取消后，原时段可重新预订', async () => {
    const cancelled = await req('/api/bookings/h1/cancel', { method: 'POST' });
    expect(cancelled.status).toBe(200);
    expect(cancelled.body.status).toBe('cancelled');

    const rebooked = await req('/api/bookings', {
      method: 'POST',
      body: booking({ date: '2026-05-10', start: '10:00', end: '11:00', attendees: 4 }),
    });
    expect(rebooked.status).toBe(201);
    expect(rebooked.body.id).not.toBe('h1');
  });

  it('不同会议室或不同日期同一时段互不冲突', async () => {
    const otherRoom = await req('/api/bookings', {
      method: 'POST',
      body: booking({
        roomId: 'gamma',
        date: '2026-05-10',
        start: '10:00',
        end: '11:00',
        attendees: 8,
      }),
    });
    expect(otherRoom.status).toBe(201);

    const otherDate = await req('/api/bookings', {
      method: 'POST',
      body: booking({ date: '2026-05-12', start: '10:00', end: '11:00' }),
    });
    expect(otherDate.status).toBe(201);
  });
});

describe('API 预订校验（创建）', () => {
  it('营业时间边界：08:00 开始与 20:00 结束合法，越界返回 400', async () => {
    const early = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'beta', date: '2026-06-01', start: '08:00', end: '09:00', attendees: 5 }),
    });
    expect(early.status).toBe(201);

    const late = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'delta', date: '2026-06-01', start: '16:00', end: '20:00', attendees: 10 }),
    });
    expect(late.status).toBe(201);

    const tooEarly = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'delta', date: '2026-06-02', start: '07:59', end: '09:00' }),
    });
    expect(tooEarly.status).toBe(400);

    const tooLate = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'delta', date: '2026-06-02', start: '19:00', end: '20:01' }),
    });
    expect(tooLate.status).toBe(400);
  });

  it('时长上限：240 分钟合法，241 分钟返回 400', async () => {
    const ok = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'delta', date: '2026-06-02', start: '10:00', end: '14:00' }),
    });
    expect(ok.status).toBe(201);

    const tooLong = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'delta', date: '2026-06-03', start: '10:00', end: '14:01' }),
    });
    expect(tooLong.status).toBe(400);
  });

  it('结束时间不晚于开始时间及非法时间格式返回 400', async () => {
    const payloads = [
      { start: '10:00', end: '10:00' },
      { start: '11:00', end: '10:00' },
      { start: '25:00', end: '26:00' },
      { start: '9:00', end: '10:00' },
      { start: '09:60', end: '10:30' },
      { start: '09:00', end: '10:0' },
      { start: 900, end: '10:00' },
    ];
    for (const payload of payloads) {
      const res = await req('/api/bookings', {
        method: 'POST',
        body: booking({ date: '2026-06-04', ...payload }),
      });
      expect(res.status, JSON.stringify(payload)).toBe(400);
      expect(typeof res.body.error, JSON.stringify(payload)).toBe('string');
    }
  });

  it('非法日期返回 400，闰年合法日期可预订', async () => {
    const invalidDates = [
      '2026-02-30',
      '2026-02-29',
      '2026-13-01',
      '2026-00-10',
      '2026-06-31',
      '2026/06/01',
      '20260601',
      '2026-1-5',
      '',
    ];
    for (const date of invalidDates) {
      const res = await req('/api/bookings', {
        method: 'POST',
        body: booking({ date, start: '09:00', end: '10:00' }),
      });
      expect(res.status, `date=${JSON.stringify(date)}`).toBe(400);
    }

    const leap = await req('/api/bookings', {
      method: 'POST',
      body: booking({ date: '2028-02-29', start: '09:00', end: '10:00' }),
    });
    expect(leap.status).toBe(201);
  });

  it('人数校验：必须为整数且 1 <= attendees <= capacity', async () => {
    const atCapacity = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'alpha', date: '2026-06-10', start: '09:00', end: '10:00', attendees: 4 }),
    });
    expect(atCapacity.status).toBe(201);

    const invalidAttendees = [5, 0, -2, 2.5];
    for (const attendees of invalidAttendees) {
      const res = await req('/api/bookings', {
        method: 'POST',
        body: booking({ roomId: 'alpha', date: '2026-06-11', start: '09:00', end: '10:00', attendees }),
      });
      expect(res.status, `attendees=${attendees}`).toBe(400);
    }
  });

  it('标题与预订人必填且去除空白后非空；不存在的会议室返回 404', async () => {
    const invalidPayloads = [
      booking({ title: '' }),
      booking({ title: '   ' }),
      booking({ organizer: '' }),
      booking({ organizer: '  \t ' }),
      (() => {
        const payload = booking();
        delete payload.title;
        return payload;
      })(),
      (() => {
        const payload = booking();
        delete payload.organizer;
        return payload;
      })(),
    ];
    for (const payload of invalidPayloads) {
      const res = await req('/api/bookings', { method: 'POST', body: payload });
      expect(res.status, JSON.stringify(payload)).toBe(400);
    }

    const missingRoom = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'ghost-room' }),
    });
    expect(missingRoom.status).toBe(404);
    expect(typeof missingRoom.body.error).toBe('string');
  });

  it('成功创建返回 201 与完整字段，并可在列表中查询到', async () => {
    const created = await req('/api/bookings', {
      method: 'POST',
      body: booking({
        roomId: 'gamma',
        title: '验收会议',
        organizer: '验收员',
        date: '2026-06-05',
        start: '09:00',
        end: '10:00',
        attendees: 9,
      }),
    });
    expect(created.status).toBe(201);
    expect(typeof created.body.id).toBe('string');
    expect(created.body.id.length).toBeGreaterThan(0);
    expect(created.body).toMatchObject({
      roomId: 'gamma',
      title: '验收会议',
      organizer: '验收员',
      date: '2026-06-05',
      start: '09:00',
      end: '10:00',
      attendees: 9,
      status: 'confirmed',
    });
    expect(typeof created.body.createdAt).toBe('string');

    const list = await req('/api/bookings?date=2026-06-05');
    expect(list.status).toBe(200);
    expect(list.body.map((item) => item.id)).toContain(created.body.id);
  });
});

describe('API 编辑 PATCH', () => {
  it('仅修改标题/预订人（时间不变）时排除自身、不报冲突', async () => {
    const res = await req('/api/bookings/h1', {
      method: 'PATCH',
      body: { title: '改名后的周会', organizer: '新预订人' },
    });
    expect(res.status).toBe(200);
    expect(res.body).toMatchObject({
      id: 'h1',
      title: '改名后的周会',
      organizer: '新预订人',
      roomId: 'alpha',
      date: '2026-05-10',
      start: '10:00',
      end: '11:00',
      status: 'confirmed',
    });

    const list = await req('/api/bookings?date=2026-05-10&roomId=alpha');
    expect(list.body.find((item) => item.id === 'h1').title).toBe('改名后的周会');
  });

  it('编辑时与其他预订重叠返回 409，相邻时段与不重叠修改成功', async () => {
    const first = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'gamma', date: '2026-06-06', start: '10:00', end: '11:00', attendees: 8 }),
    });
    expect(first.status).toBe(201);
    const second = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'gamma', date: '2026-06-06', start: '12:00', end: '13:00', attendees: 8 }),
    });
    expect(second.status).toBe(201);

    const conflict = await req(`/api/bookings/${second.body.id}`, {
      method: 'PATCH',
      body: { start: '10:30', end: '11:30' },
    });
    expect(conflict.status).toBe(409);
    expect(conflict.body.error).toContain('冲突');

    const adjacentLeft = await req(`/api/bookings/${second.body.id}`, {
      method: 'PATCH',
      body: { start: '11:00', end: '12:00' },
    });
    expect(adjacentLeft.status).toBe(200);
    expect(adjacentLeft.body).toMatchObject({ start: '11:00', end: '12:00' });

    const adjacentRight = await req(`/api/bookings/${second.body.id}`, {
      method: 'PATCH',
      body: { start: '13:00', end: '14:00' },
    });
    expect(adjacentRight.status).toBe(200);
    expect(adjacentRight.body).toMatchObject({ start: '13:00', end: '14:00' });
  });

  it('编辑合并后仍按全部规则校验：营业时间/时长/容量/会议室/日期', async () => {
    const created = await req('/api/bookings', {
      method: 'POST',
      body: booking({
        roomId: 'alpha',
        date: '2026-06-07',
        start: '09:00',
        end: '10:00',
        attendees: 2,
      }),
    });
    expect(created.status).toBe(201);
    const id = created.body.id;

    const tooLong = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { end: '13:01' },
    });
    expect(tooLong.status).toBe(400);

    const beforeOpen = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { start: '07:30', end: '08:30' },
    });
    expect(beforeOpen.status).toBe(400);

    const afterClose = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { start: '17:00', end: '20:30' },
    });
    expect(afterClose.status).toBe(400);

    const overCapacity = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { attendees: 5 },
    });
    expect(overCapacity.status).toBe(400);

    const newRoomOverCapacity = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { roomId: 'beta', attendees: 7 },
    });
    expect(newRoomOverCapacity.status).toBe(400);

    const ghostRoom = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { roomId: 'ghost-room' },
    });
    expect(ghostRoom.status).toBe(404);

    const badDate = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { date: '2026-02-30' },
    });
    expect(badDate.status).toBe(400);

    const badTime = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { start: '9:00' },
    });
    expect(badTime.status).toBe(400);

    // 以上失败请求不得污染原预订
    const list = await req('/api/bookings?date=2026-06-07');
    expect(list.body).toHaveLength(1);
    expect(list.body[0]).toMatchObject({
      id,
      roomId: 'alpha',
      date: '2026-06-07',
      start: '09:00',
      end: '10:00',
      attendees: 2,
    });

    // 合法合并校验应成功：换到容量足够的会议室并延长到 4 小时
    const validPatch = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { roomId: 'delta', attendees: 12, start: '08:00', end: '12:00' },
    });
    expect(validPatch.status).toBe(200);
    expect(validPatch.body).toMatchObject({
      roomId: 'delta',
      attendees: 12,
      start: '08:00',
      end: '12:00',
    });
  });

  it('编辑不存在的预订返回 404；已取消预订不可编辑返回 400', async () => {
    const missing = await req('/api/bookings/no-such-booking', {
      method: 'PATCH',
      body: { title: 'x' },
    });
    expect(missing.status).toBe(404);
    expect(typeof missing.body.error).toBe('string');

    const cancelled = await req('/api/bookings/h2/cancel', { method: 'POST' });
    expect(cancelled.status).toBe(200);

    const editCancelled = await req('/api/bookings/h2', {
      method: 'PATCH',
      body: { title: '尝试修改已取消预订' },
    });
    expect(editCancelled.status).toBe(400);
    expect(typeof editCancelled.body.error).toBe('string');
  });

  it('编辑切换会议室后原会议室释放、新会议室占用', async () => {
    const created = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'alpha', date: '2026-06-08', start: '10:00', end: '11:00' }),
    });
    expect(created.status).toBe(201);
    const id = created.body.id;

    const moved = await req(`/api/bookings/${id}`, {
      method: 'PATCH',
      body: { roomId: 'delta' },
    });
    expect(moved.status).toBe(200);
    expect(moved.body.roomId).toBe('delta');

    const oldRoom = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'alpha', date: '2026-06-08', start: '10:00', end: '11:00' }),
    });
    expect(oldRoom.status).toBe(201);

    const newRoom = await req('/api/bookings', {
      method: 'POST',
      body: booking({ roomId: 'delta', date: '2026-06-08', start: '10:00', end: '11:00' }),
    });
    expect(newRoom.status).toBe(409);
  });
});

describe('API 取消', () => {
  it('取消预订返回 200 并持久化状态，重复取消保持幂等', async () => {
    const first = await req('/api/bookings/h1/cancel', { method: 'POST' });
    expect(first.status).toBe(200);
    expect(first.body.status).toBe('cancelled');

    const second = await req('/api/bookings/h1/cancel', { method: 'POST' });
    expect(second.status).toBe(200);
    expect(second.body.status).toBe('cancelled');

    const cancelledList = await req('/api/bookings?date=2026-05-10&status=cancelled');
    expect(cancelledList.status).toBe(200);
    expect(cancelledList.body.map((item) => item.id).sort()).toEqual(['h1', 'h2']);
  });

  it('取消不存在的预订返回 404 且响应体为 JSON error', async () => {
    const res = await req('/api/bookings/no-such-booking/cancel', { method: 'POST' });
    expect(res.status).toBe(404);
    expect(typeof res.body.error).toBe('string');
    expect(res.body.error.length).toBeGreaterThan(0);
  });
});

describe('API 会议室查询', () => {
  it('默认按容量升序、id 升序排序', async () => {
    const res = await req('/api/rooms');
    expect(res.status).toBe(200);
    expect(res.body.map((room) => room.id)).toEqual(['alpha', 'beta', 'gamma', 'delta']);
  });

  it('minCapacity 为闭区间（等于满足），非法值返回 400', async () => {
    const equalFour = await req('/api/rooms?minCapacity=4');
    expect(equalFour.status).toBe(200);
    expect(equalFour.body.map((room) => room.id)).toEqual(['alpha', 'beta', 'gamma', 'delta']);

    const equalSix = await req('/api/rooms?minCapacity=6');
    expect(equalSix.status).toBe(200);
    expect(equalSix.body.map((room) => room.id)).toEqual(['beta', 'gamma', 'delta']);

    const aboveFive = await req('/api/rooms?minCapacity=5');
    expect(aboveFive.status).toBe(200);
    expect(aboveFive.body.map((room) => room.id)).toEqual(['beta', 'gamma', 'delta']);

    const none = await req('/api/rooms?minCapacity=13');
    expect(none.status).toBe(200);
    expect(none.body).toEqual([]);

    for (const bad of ['abc', '-1', '4.5', '4abc']) {
      const res = await req(`/api/rooms?minCapacity=${bad}`);
      expect(res.status, `minCapacity=${bad}`).toBe(400);
    }
  });

  it('equipment 需同时具备全部设备（AND 而非 OR）', async () => {
    const projectorVideo = await req('/api/rooms?equipment=projector,video');
    expect(projectorVideo.status).toBe(200);
    expect(projectorVideo.body.map((room) => room.id)).toEqual(['delta']);

    const whiteboardVideo = await req('/api/rooms?equipment=whiteboard,video');
    expect(whiteboardVideo.body.map((room) => room.id)).toEqual(['gamma', 'delta']);

    const projector = await req('/api/rooms?equipment=projector');
    expect(projector.body.map((room) => room.id)).toEqual(['alpha', 'beta', 'delta']);

    const projectorWhiteboard = await req('/api/rooms?equipment=projector,whiteboard');
    expect(projectorWhiteboard.body.map((room) => room.id)).toEqual(['alpha', 'delta']);

    const unknown = await req('/api/rooms?equipment=tv');
    expect(unknown.status).toBe(200);
    expect(unknown.body).toEqual([]);
  });

  it('可用性过滤：排除有 confirmed 重叠预订的会议室，相邻与已取消不排除', async () => {
    // 2026-05-10：alpha 10-11 confirmed，beta 10-11 cancelled，gamma 14-16 confirmed
    const sameSlot = await req('/api/rooms?date=2026-05-10&start=10:00&end=11:00');
    expect(sameSlot.status).toBe(200);
    expect(sameSlot.body.map((room) => room.id)).toEqual(['beta', 'gamma', 'delta']);

    const adjacent = await req('/api/rooms?date=2026-05-10&start=11:00&end=12:00');
    expect(adjacent.status).toBe(200);
    expect(adjacent.body.map((room) => room.id)).toEqual(['alpha', 'beta', 'gamma', 'delta']);

    const overlappingGamma = await req('/api/rooms?date=2026-05-10&start=15:00&end=17:00');
    expect(overlappingGamma.status).toBe(200);
    expect(overlappingGamma.body.map((room) => room.id)).toEqual(['alpha', 'beta', 'delta']);

    const spanning = await req('/api/rooms?date=2026-05-10&start=10:00&end=12:00');
    expect(spanning.status).toBe(200);
    expect(spanning.body.map((room) => room.id)).toEqual(['beta', 'gamma', 'delta']);
  });

  it('日期时段参数不完整或非法返回 400', async () => {
    const cases = [
      'date=2026-05-10&start=10:00',
      'date=2026-05-10&end=11:00',
      'start=10:00&end=11:00',
      'date=2026-05-10&start=10:00&end=09:00',
      'date=bad&start=10:00&end=11:00',
      'date=2026-05-10&start=25:00&end=26:00',
    ];
    for (const query of cases) {
      const res = await req(`/api/rooms?${query}`);
      expect(res.status, query).toBe(400);
      expect(typeof res.body.error, query).toBe('string');
    }
  });

  it('minCapacity + equipment + 可用性组合筛选', async () => {
    const res = await req(
      '/api/rooms?date=2026-05-10&start=10:00&end=11:00&minCapacity=6&equipment=whiteboard',
    );
    expect(res.status).toBe(200);
    expect(res.body.map((room) => room.id)).toEqual(['gamma', 'delta']);
  });
});

describe('API 预订列表查询', () => {
  it('status 过滤有效（confirmed/cancelled），非法 status 返回 400', async () => {
    const confirmed = await req('/api/bookings?date=2026-05-10&status=confirmed');
    expect(confirmed.status).toBe(200);
    expect(confirmed.body.map((item) => item.id)).toEqual(['h1', 'h3']);

    const cancelled = await req('/api/bookings?date=2026-05-10&status=cancelled');
    expect(cancelled.status).toBe(200);
    expect(cancelled.body.map((item) => item.id)).toEqual(['h2']);

    for (const bad of ['foo', 'CONFIRMED', 'pending']) {
      const res = await req(`/api/bookings?status=${bad}`);
      expect(res.status, `status=${bad}`).toBe(400);
    }
  });

  it('按日期升序、开始时间升序排序', async () => {
    const created = [];
    const specs = [
      { date: '2026-06-12', start: '14:00', end: '15:00' }, // A
      { date: '2026-06-11', start: '15:00', end: '16:00' }, // B
      { date: '2026-06-11', start: '09:00', end: '10:00' }, // C
      { date: '2026-06-12', start: '09:00', end: '10:00' }, // D
    ];
    for (const spec of specs) {
      const res = await req('/api/bookings', {
        method: 'POST',
        body: booking({ roomId: 'delta', ...spec }),
      });
      expect(res.status).toBe(201);
      created.push(res.body.id);
    }

    const list = await req('/api/bookings?roomId=delta');
    expect(list.status).toBe(200);
    expect(list.body.map((item) => item.id)).toEqual([
      created[2], // 2026-06-11 09:00
      created[1], // 2026-06-11 15:00
      created[3], // 2026-06-12 09:00
      created[0], // 2026-06-12 14:00
    ]);
  });

  it('date 与 roomId 精确过滤；未传 status 时返回全部状态', async () => {
    const byDate = await req('/api/bookings?date=2026-05-10');
    expect(byDate.status).toBe(200);
    expect(byDate.body.map((item) => item.id)).toEqual(['h1', 'h2', 'h3']);

    const byRoom = await req('/api/bookings?roomId=beta');
    expect(byRoom.status).toBe(200);
    expect(byRoom.body.map((item) => item.id)).toEqual(['h2']);

    const both = await req('/api/bookings?date=2026-05-10&roomId=alpha');
    expect(both.body.map((item) => item.id)).toEqual(['h1']);

    const none = await req('/api/bookings?date=2099-01-01');
    expect(none.status).toBe(200);
    expect(none.body).toEqual([]);
  });
});
