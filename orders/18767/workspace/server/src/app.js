import express from 'express';
import { overlaps, validateBooking } from './rules.js';

const EDITABLE_FIELDS = ['roomId', 'title', 'organizer', 'date', 'start', 'end', 'attendees'];

export function createApp(store) {
  const app = express();
  app.use(express.json());

  app.get('/api/health', (req, res) => {
    res.json({ status: 'ok' });
  });

  app.get('/api/rooms', (req, res) => {
    const { minCapacity, equipment } = req.query;
    let result = store.rooms;

    if (minCapacity !== undefined) {
      const threshold = Number(minCapacity);
      result = result.filter((room) => room.capacity > threshold);
    }

    if (equipment) {
      const required = String(equipment)
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean);
      result = result.filter((room) =>
        required.some((item) => room.equipment.includes(item)),
      );
    }

    // TODO: 尚未处理 date/start/end 的可用性过滤与排序。
    res.json(result);
  });

  app.get('/api/bookings', (req, res) => {
    const { date, roomId } = req.query;
    let result = store.bookings;

    if (date) {
      result = result.filter((booking) => booking.date === date);
    }
    if (roomId) {
      result = result.filter((booking) => booking.roomId === roomId);
    }

    // TODO: status 过滤与排序尚未实现。
    res.json(result);
  });

  app.post('/api/bookings', (req, res) => {
    const body = req.body || {};
    const room = store.findRoom(body.roomId);
    if (!room) {
      return res.status(404).json({ error: '会议室不存在' });
    }

    const invalid = validateBooking(body, room, store);
    if (invalid) {
      return res.status(invalid.status).json({ error: invalid.error });
    }

    const booking = {
      id: store.nextBookingId(),
      roomId: body.roomId,
      title: body.title,
      organizer: body.organizer,
      date: body.date,
      start: body.start,
      end: body.end,
      attendees: body.attendees,
      status: 'confirmed',
      createdAt: new Date().toISOString(),
    };
    store.addBooking(booking);
    return res.status(201).json(booking);
  });

  app.patch('/api/bookings/:id', (req, res) => {
    const booking = store.findBooking(req.params.id);
    if (!booking) {
      return res.status(404).json({ error: '预订不存在' });
    }

    const updates = {};
    for (const field of EDITABLE_FIELDS) {
      if (req.body && Object.prototype.hasOwnProperty.call(req.body, field)) {
        updates[field] = req.body[field];
      }
    }
    const updated = { ...booking, ...updates };

    const conflict = store.bookings.some(
      (other) =>
        other.roomId === updated.roomId &&
        other.date === updated.date &&
        overlaps(updated, other),
    );
    if (conflict) {
      return res.status(409).json({ error: '该时段与已有预订冲突' });
    }

    Object.assign(booking, updates);
    return res.json(booking);
  });

  app.post('/api/bookings/:id/cancel', (req, res) => {
    const booking = store.findBooking(req.params.id);
    booking.status = 'cancelled';
    return res.json(booking);
  });

  return app;
}
