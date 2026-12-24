import { useState } from 'react';

function createInitialForm(date) {
  return {
    title: '',
    organizer: '',
    roomId: '',
    date,
    start: '09:00',
    end: '10:00',
    attendees: 1,
  };
}

export default function BookingForm({ rooms, initialDate, onSubmit, submitting, error }) {
  const [form, setForm] = useState(() => createInitialForm(initialDate));

  function update(field) {
    return (event) => {
      setForm((prev) => ({ ...prev, [field]: event.target.value }));
    };
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const payload = { ...form, attendees: Number(form.attendees) };
    const ok = await onSubmit(payload);
    if (ok) {
      setForm((prev) => ({ ...prev, title: '', organizer: '', attendees: 1 }));
    }
  }

  return (
    <form className="card" aria-label="新建预订" onSubmit={handleSubmit}>
      <h2>新建预订</h2>
      {error ? (
        <div className="error" role="alert">
          {error}
        </div>
      ) : null}

      <div className="field">
        <label htmlFor="booking-title">标题</label>
        <input id="booking-title" type="text" value={form.title} onChange={update('title')} />
      </div>

      <div className="field">
        <label htmlFor="booking-organizer">预订人</label>
        <input
          id="booking-organizer"
          type="text"
          value={form.organizer}
          onChange={update('organizer')}
        />
      </div>

      <div className="field">
        <label htmlFor="booking-room">会议室</label>
        <select id="booking-room" value={form.roomId} onChange={update('roomId')}>
          <option value="">请选择会议室</option>
          {rooms.map((room) => (
            <option key={room.id} value={room.id}>
              {room.name}（可容纳 {room.capacity} 人）
            </option>
          ))}
        </select>
      </div>

      <div className="field">
        <label htmlFor="booking-date">预订日期</label>
        <input id="booking-date" type="date" value={form.date} onChange={update('date')} />
      </div>

      <div className="field">
        <label htmlFor="booking-start">开始时间</label>
        <input id="booking-start" type="time" value={form.start} onChange={update('start')} />
      </div>

      <div className="field">
        <label htmlFor="booking-end">结束时间</label>
        <input id="booking-end" type="time" value={form.end} onChange={update('end')} />
      </div>

      <div className="field">
        <label htmlFor="booking-attendees">人数</label>
        <input
          id="booking-attendees"
          type="number"
          min="1"
          value={form.attendees}
          onChange={update('attendees')}
        />
      </div>

      <button type="submit" disabled={submitting}>
        提交预订
      </button>
    </form>
  );
}
