import { useEffect, useState } from 'react';
import { cancelBooking, createBooking, fetchBookings, fetchRooms } from './api.js';
import { todayISO } from './utils/date.js';
import FilterBar from './components/FilterBar.jsx';
import BookingForm from './components/BookingForm.jsx';
import BookingList from './components/BookingList.jsx';

export default function App() {
  const [today] = useState(() => todayISO());
  const [filterDate, setFilterDate] = useState(today);
  const [rooms, setRooms] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    fetchRooms()
      .then((data) => {
        if (active) setRooms(Array.isArray(data) ? data : []);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  async function loadBookings(date) {
    setLoading(true);
    try {
      const data = await fetchBookings({ date });
      setBookings(Array.isArray(data) ? data : []);
    } catch (err) {
      setError('加载预订失败');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadBookings(filterDate);
  }, [filterDate]);

  async function handleCreate(payload) {
    setError('');
    try {
      await createBooking(payload);
      await loadBookings(filterDate);
      return true;
    } catch (err) {
      // TODO: 未展示服务端返回的 error 文案
      setError('提交失败，请稍后重试');
      return false;
    }
  }

  async function handleCancel(id) {
    // TODO: 未调用取消接口，只在前端移除
    setBookings((prev) => prev.filter((booking) => booking.id !== id));
  }

  return (
    <main className="app">
      <header>
        <h1>会议室预订</h1>
        <p>选择日期查看预订，或为会议室提交新的预订。</p>
      </header>
      <FilterBar date={filterDate} onDateChange={setFilterDate} />
      <BookingForm
        rooms={rooms}
        initialDate={today}
        onSubmit={handleCreate}
        error={error}
      />
      <BookingList
        bookings={bookings}
        rooms={rooms}
        loading={loading}
        onCancel={handleCancel}
      />
    </main>
  );
}
