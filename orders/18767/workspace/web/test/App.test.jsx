// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import App from '../src/App.jsx';

const ROOMS = [
  { id: 'r1', name: '松涛厅', capacity: 4, floor: 2, equipment: ['projector', 'whiteboard'] },
  { id: 'r2', name: '竹韵厅', capacity: 8, floor: 2, equipment: ['projector', 'video'] },
];

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => (body === undefined ? '' : JSON.stringify(body)),
    json: async () => body,
  };
}

function installFetchMock() {
  const state = { bookings: [], postCalls: [] };
  const fetchMock = vi.fn(async (url, options = {}) => {
    const parsed = new URL(url, 'http://localhost');
    const method = (options.method || 'GET').toUpperCase();
    if (parsed.pathname === '/api/rooms' && method === 'GET') {
      return jsonResponse(ROOMS);
    }
    if (parsed.pathname === '/api/bookings' && method === 'GET') {
      const date = parsed.searchParams.get('date');
      const list = state.bookings.filter((booking) => !date || booking.date === date);
      return jsonResponse(list);
    }
    if (parsed.pathname === '/api/bookings' && method === 'POST') {
      const payload = JSON.parse(options.body || '{}');
      state.postCalls.push(payload);
      const booking = {
        id: `b${100 + state.bookings.length}`,
        ...payload,
        status: 'confirmed',
        createdAt: new Date().toISOString(),
      };
      state.bookings.push(booking);
      return jsonResponse(booking, 201);
    }
    return jsonResponse({ error: '未找到路由' }, 404);
  });
  globalThis.fetch = fetchMock;
  return { state, fetchMock };
}

beforeEach(() => {
  vi.restoreAllMocks();
});

afterEach(() => {
  cleanup();
});

describe('会议室预订前端（基础回归）', () => {
  it('渲染表单与会议室选项', async () => {
    installFetchMock();
    render(<App />);
    expect(screen.getByRole('heading', { name: '会议室预订' })).toBeInTheDocument();
    expect(screen.getByLabelText('标题')).toBeInTheDocument();
    expect(screen.getByLabelText('预订人')).toBeInTheDocument();
    await waitFor(() => {
      const options = screen.getByLabelText('会议室').querySelectorAll('option');
      expect(options.length).toBe(3);
    });
  });

  it('提交合法预订后刷新列表并展示新预订', async () => {
    const { state } = installFetchMock();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByLabelText('会议室').querySelectorAll('option').length).toBe(3);
    });

    fireEvent.change(screen.getByLabelText('标题'), { target: { value: '站会' } });
    fireEvent.change(screen.getByLabelText('预订人'), { target: { value: '陈晨' } });
    fireEvent.change(screen.getByLabelText('会议室'), { target: { value: 'r1' } });
    fireEvent.change(screen.getByLabelText('人数'), { target: { value: '3' } });
    fireEvent.click(screen.getByRole('button', { name: '提交预订' }));

    await waitFor(() => {
      expect(screen.getByText('站会')).toBeInTheDocument();
    });
    expect(state.postCalls).toHaveLength(1);
    expect(state.postCalls[0]).toMatchObject({
      roomId: 'r1',
      title: '站会',
      organizer: '陈晨',
      attendees: 3,
    });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });
});
