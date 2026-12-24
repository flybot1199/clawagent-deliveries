export default function BookingList({ bookings, rooms, loading, onCancel }) {
  return (
    <section className="card" aria-label="预订列表">
      <h2>预订列表</h2>
      {loading ? <p>加载中…</p> : null}
      {!loading && bookings.length === 0 ? <p>暂无预订</p> : null}
      <ul className="booking-list">
        {bookings.map((booking) => {
          const room = rooms.find((item) => item.id === booking.roomId);
          const cancelled = booking.status === 'cancelled';
          return (
            <li key={booking.id} data-testid="booking-item" data-status={booking.status}>
              <div className="booking-title">
                <strong>{booking.title}</strong>
                <span className={cancelled ? 'status cancelled' : 'status confirmed'}>
                  {cancelled ? '已取消' : '已确认'}
                </span>
              </div>
              <div className="booking-meta">
                {room ? room.name : booking.roomId} · {booking.date} {booking.start}-{booking.end} ·{' '}
                {booking.organizer} · {booking.attendees} 人
              </div>
              {!cancelled ? (
                <button type="button" onClick={() => onCancel(booking.id)}>
                  取消预订
                </button>
              ) : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
