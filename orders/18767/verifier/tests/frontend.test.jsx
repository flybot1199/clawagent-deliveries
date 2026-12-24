// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom/vitest';
import App from '../../web/src/App.jsx';

const FRONT_ROOMS = [
  { id: 'rm-a', name: '星河厅', capacity: 4, floor: 1, equipment: ['projector', 'whiteboard'] },
  { id: 'rm-b', name: '云帆厅', capacity: 6, floor: 2, equipment: ['projector'] },
  { id: 'rm-c', name: '远山厅', capacity: 10, floor: 3, equipment: ['video', 'whiteboard'] },
  { id: 'rm-d', name: '长风厅', capacity: 12, floor: 4, equipment: ['projector', 'video', 'whiteboard'] },
];

function pad(value) {
  return String(value).padStart(2, '0');
}

function todayLocal(date = new Date()) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => (body === undefined ? '' : JSON.stringify(body)),
    json: async () => body,
  };
}

function abortError() {
  if (typeof DOMException === 'function') {
    return new DOMException('The operation was aborted.', 'AbortError');
  }
  const error = new Error('The operation was aborted.');
  error.name = 'AbortError';
  return error;
}

function createDeferred(signal) {
  let settled = false;
  let resolveFn;
  let rejectFn;
  const promise = new Promise((resolve, reject) => {
    resolveFn = resolve;
    rejectFn = reject;
  });
  const settle = (fn, value) => {
    if (settled) return;
    settled = true;
    fn(value);
  };
  if (signal) {
    if (signal.aborted) {
      settle(rejectFn, abortError());
    } else {
      signal.addEventListener('abort', () => settle(rejectFn, abortError()), { once: true });
    }
  }
  return {
    promise,
    resolve: (value) => settle(resolveFn, value),
    reject: (error) => settle(rejectFn, error),
  };
}

function createMock({ bookings = [], override } = {}) {
  const state = {
    rooms: FRONT_ROOMS,
    bookings: bookings.map((item) => ({ ...item })),
    calls: [],
  };
  let nextId = 1;

  const fetchMock = vi.fn((url, options = {}) => {
    const parsed = new URL(url, 'http://localhost');
    const method = (options.method || 'GET').toUpperCase();
    const record = {
      method,
      path: parsed.pathname,
      params: Object.fromEntries(parsed.searchParams.entries()),
      body: options.body ? JSON.parse(options.body) : undefined,
    };
    state.calls.push(record);

    if (override) {
      const custom = override(record, { state, jsonResponse, signal: options.signal });
      if (custom !== undefined) return custom;
    }

    if (record.path === '/api/rooms' && method === 'GET') {
      return jsonResponse(state.rooms);
    }
    if (record.path === '/api/bookings' && method === 'GET') {
      const filtered = state.bookings
        .filter((item) => !record.params.date || item.date === record.params.date)
        .filter((item) => !record.params.roomId || item.roomId === record.params.roomId)
        .filter((item) => !record.params.status || item.status === record.params.status)
        .sort(
          (a, b) =>
            a.date.localeCompare(b.date) ||
            a.start.localeCompare(b.start) ||
            a.id.localeCompare(b.id),
        );
      return jsonResponse(filtered);
    }
    if (record.path === '/api/bookings' && method === 'POST') {
      const created = {
        id: `n${nextId}`,
        ...record.body,
        status: 'confirmed',
        createdAt: new Date().toISOString(),
      };
      nextId += 1;
      state.bookings.push(created);
      return jsonResponse(created, 201);
    }
    const cancelMatch = /^\/api\/bookings\/([^/]+)\/cancel$/.exec(record.path);
    if (cancelMatch && method === 'POST') {
      const target = state.bookings.find(
        (item) => item.id === decodeURIComponent(cancelMatch[1]),
      );
      if (!target) return jsonResponse({ error: '预订不存在' }, 404);
      target.status = 'cancelled';
      return jsonResponse(target);
    }
    return jsonResponse({ error: '未找到路由' }, 404);
  });

  globalThis.fetch = fetchMock;
  return { state, fetchMock };
}

async function waitForRooms() {
  await waitFor(() => {
    const options = screen.getByLabelText('会议室').querySelectorAll('option');
    expect(options.length).toBe(FRONT_ROOMS.length + 1);
  });
}

function fillForm({ title = '验收会议', organizer = '验收员', roomId = 'rm-b', attendees } = {}) {
  fireEvent.change(screen.getByLabelText('标题'), { target: { value: title } });
  fireEvent.change(screen.getByLabelText('预订人'), { target: { value: organizer } });
  fireEvent.change(screen.getByLabelText('会议室'), { target: { value: roomId } });
  if (attendees !== undefined) {
    fireEvent.change(screen.getByLabelText('人数'), { target: { value: String(attendees) } });
  }
}

function optionForRoom(name) {
  const select = screen.getByLabelText('会议室');
  return Array.from(select.querySelectorAll('option')).find((option) =>
    option.textContent.includes(name),
  );
}

function isRoomAvailable(name) {
  const option = optionForRoom(name);
  return Boolean(option) && !option.disabled;
}

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe('前端：本地日期与基础回归', () => {
  it('默认“查看日期”和“预订日期”使用本地时区的今天（Asia/Shanghai 凌晨不倒退一天）', async () => {
    const instant = new Date('2026-03-01T16:30:00Z');
    const expected = `${instant.getFullYear()}-${pad(instant.getMonth() + 1)}-${pad(
      instant.getDate(),
    )}`;
    expect(expected, '请在 TZ=Asia/Shanghai 下运行 verifier（verify.sh 已默认设置）').toBe(
      '2026-03-02',
    );

    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(instant);
    const { state } = createMock();
    render(<App />);
    expect(screen.getByLabelText('查看日期')).toHaveValue('2026-03-02');
    expect(screen.getByLabelText('预订日期')).toHaveValue('2026-03-02');
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(
      state.calls.some(
        (call) =>
          call.method === 'GET' && call.path === '/api/bookings' && call.params.date === '2026-03-02',
      ),
    ).toBe(true);
  });

  it('提交合法预订后刷新列表并展示新预订（回归）', async () => {
    const { state } = createMock();
    render(<App />);
    await waitForRooms();
    fillForm({ title: '正常会议', organizer: '验收员', roomId: 'rm-b', attendees: 3 });
    fireEvent.click(screen.getByRole('button', { name: '提交预订' }));
    await waitFor(() => expect(screen.getByText('正常会议')).toBeInTheDocument());
    expect(state.calls.filter((call) => call.method === 'POST' && call.path === '/api/bookings')).toHaveLength(1);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});

describe('前端：表单校验与错误提示', () => {
  it('提交冲突时在 role=alert 展示服务端返回的 error 文案（409）', async () => {
    const { state } = createMock({
      override: (record) =>
        record.method === 'POST' && record.path === '/api/bookings'
          ? jsonResponse({ error: '该时段与已有预订冲突' }, 409)
          : undefined,
    });
    render(<App />);
    await waitForRooms();
    fillForm({ title: '冲突会议', organizer: '验收员', roomId: 'rm-b', attendees: 2 });
    fireEvent.click(screen.getByRole('button', { name: '提交预订' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('该时段与已有预订冲突');
    expect(state.calls.filter((call) => call.method === 'POST' && call.path === '/api/bookings')).toHaveLength(1);
  });

  it('提交校验失败时同样展示服务端返回的 error 文案（400）', async () => {
    createMock({
      override: (record) =>
        record.method === 'POST' && record.path === '/api/bookings'
          ? jsonResponse({ error: '人数不能超过会议室容量（4）' }, 400)
          : undefined,
    });
    render(<App />);
    await waitForRooms();
    fillForm({ title: '超员会议', organizer: '验收员', roomId: 'rm-a', attendees: 8 });
    fireEvent.click(screen.getByRole('button', { name: '提交预订' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('人数不能超过会议室容量（4）');
  });

  it('会议室下拉按人数限制容量不足的会议室，人数变化后实时更新', async () => {
    createMock();
    render(<App />);
    await waitForRooms();

    expect(isRoomAvailable('星河厅')).toBe(true);
    expect(isRoomAvailable('云帆厅')).toBe(true);

    fireEvent.change(screen.getByLabelText('人数'), { target: { value: '10' } });
    await waitFor(() => {
      expect(isRoomAvailable('星河厅')).toBe(false);
      expect(isRoomAvailable('云帆厅')).toBe(false);
      expect(isRoomAvailable('远山厅')).toBe(true);
      expect(isRoomAvailable('长风厅')).toBe(true);
    });

    fireEvent.change(screen.getByLabelText('人数'), { target: { value: '5' } });
    await waitFor(() => {
      expect(isRoomAvailable('星河厅')).toBe(false);
      expect(isRoomAvailable('云帆厅')).toBe(true);
      expect(isRoomAvailable('远山厅')).toBe(true);
      expect(isRoomAvailable('长风厅')).toBe(true);
    });

    fireEvent.change(screen.getByLabelText('人数'), { target: { value: '3' } });
    await waitFor(() => expect(isRoomAvailable('星河厅')).toBe(true));
  });

  it('创建请求未返回时连续点击“提交预订”只发出一次 POST', async () => {
    const user = userEvent.setup();
    let resolvePost;
    let postCount = 0;
    const targetDate = todayLocal();
    const created = {
      id: 'n100',
      roomId: 'rm-b',
      title: '防重复会议',
      organizer: '验收员',
      date: targetDate,
      start: '09:00',
      end: '10:00',
      attendees: 3,
      status: 'confirmed',
    };
    const { state } = createMock({
      override: (record) => {
        if (record.method === 'POST' && record.path === '/api/bookings') {
          postCount += 1;
          return new Promise((resolve) => {
            resolvePost = () => {
              state.bookings.push(created);
              resolve(jsonResponse(created, 201));
            };
          });
        }
        return undefined;
      },
    });
    render(<App />);
    await waitForRooms();
    fillForm({ title: '防重复会议', roomId: 'rm-b', attendees: 3 });

    const button = screen.getByRole('button', { name: '提交预订' });
    await user.click(button);
    await user.click(button);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(postCount).toBe(1);

    await act(async () => {
      resolvePost();
    });
    await waitFor(() => expect(screen.getByText('防重复会议')).toBeInTheDocument());
  });
});

describe('前端：列表筛选竞态与取消联动', () => {
  it('快速切换“查看日期”时旧请求晚到不得覆盖最新结果', async () => {
    const deferredByDate = new Map();
    const makeBooking = (date, title, id) => ({
      id,
      roomId: 'rm-a',
      title,
      organizer: '甲',
      date,
      start: '09:00',
      end: '10:00',
      attendees: 2,
      status: 'confirmed',
      createdAt: '2026-05-01T00:00:00.000Z',
    });
    const { state } = createMock({
      override: (record, helpers) => {
        if (
          record.method === 'GET' &&
          record.path === '/api/bookings' &&
          (record.params.date === '2026-05-11' || record.params.date === '2026-05-12')
        ) {
          const deferred = createDeferred(helpers.signal);
          deferredByDate.set(record.params.date, deferred);
          return deferred.promise;
        }
        return undefined;
      },
    });
    render(<App />);
    await waitForRooms();

    const dateInput = screen.getByLabelText('查看日期');
    fireEvent.change(dateInput, { target: { value: '2026-05-11' } });
    await waitFor(() => expect(deferredByDate.has('2026-05-11')).toBe(true));
    fireEvent.change(dateInput, { target: { value: '2026-05-12' } });
    await waitFor(() => expect(deferredByDate.has('2026-05-12')).toBe(true));

    await act(async () => {
      deferredByDate
        .get('2026-05-12')
        .resolve(jsonResponse([makeBooking('2026-05-12', '五月十二日会议', 'n12')]));
    });
    await waitFor(() => expect(screen.getByText('五月十二日会议')).toBeInTheDocument());

    await act(async () => {
      deferredByDate
        .get('2026-05-11')
        .resolve(jsonResponse([makeBooking('2026-05-11', '五月十一日会议', 'n11')]));
      await new Promise((resolve) => setTimeout(resolve, 20));
    });

    expect(screen.getByText('五月十二日会议')).toBeInTheDocument();
    expect(screen.queryByText('五月十一日会议')).not.toBeInTheDocument();
    expect(
      state.calls.filter((call) => call.method === 'GET' && call.path === '/api/bookings').length,
    ).toBeGreaterThanOrEqual(3);
  });

  it('点击“取消预订”会调用取消接口并刷新列表展示已取消状态', async () => {
    const today = todayLocal();
    const { state } = createMock({
      bookings: [
        {
          id: 'bk1',
          roomId: 'rm-a',
          title: '待取消会议',
          organizer: '甲',
          date: today,
          start: '09:00',
          end: '10:00',
          attendees: 2,
          status: 'confirmed',
          createdAt: '2026-05-01T00:00:00.000Z',
        },
        {
          id: 'bk2',
          roomId: 'rm-b',
          title: '已取消会议',
          organizer: '乙',
          date: today,
          start: '11:00',
          end: '12:00',
          attendees: 3,
          status: 'cancelled',
          createdAt: '2026-05-01T00:00:01.000Z',
        },
      ],
    });
    render(<App />);
    await waitFor(() => expect(screen.getByText('待取消会议')).toBeInTheDocument());
    expect(screen.getAllByRole('button', { name: '取消预订' })).toHaveLength(1);

    fireEvent.click(screen.getByRole('button', { name: '取消预订' }));

    await waitFor(() => {
      expect(
        state.calls.some(
          (call) => call.method === 'POST' && call.path === '/api/bookings/bk1/cancel',
        ),
      ).toBe(true);
    });
    const cancelIndex = state.calls.findIndex(
      (call) => call.method === 'POST' && call.path === '/api/bookings/bk1/cancel',
    );

    await waitFor(() => {
      expect(
        state.calls
          .slice(cancelIndex + 1)
          .some((call) => call.method === 'GET' && call.path === '/api/bookings'),
      ).toBe(true);
      const item = screen.getByText('待取消会议').closest('[data-testid="booking-item"]');
      expect(item).not.toBeNull();
      expect(within(item).getByText('已取消')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: '取消预订' })).not.toBeInTheDocument();
    });
  });
});
