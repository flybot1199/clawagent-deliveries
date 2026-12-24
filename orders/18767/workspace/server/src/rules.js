// 预订业务规则（初始版本，存在缺陷，待修复）。
export const OPEN_TIME = '08:00';
export const CLOSE_TIME = '20:00';
export const MAX_DURATION_MINUTES = 240;

/**
 * 判断两个时段是否重叠。
 */
export function overlaps(a, b) {
  return a.start <= b.end && b.start <= a.end;
}

/**
 * 校验一条预订请求。
 * 返回 null 表示通过；返回 { status, error } 表示应拒绝该请求。
 */
export function validateBooking(fields, room, store, excludeId = null) {
  if (!fields || typeof fields.title !== 'string' || !fields.title.trim()) {
    return { status: 400, error: '标题不能为空' };
  }
  if (typeof fields.organizer !== 'string' || !fields.organizer.trim()) {
    return { status: 400, error: '预订人不能为空' };
  }
  if (!fields.date || !fields.start || !fields.end) {
    return { status: 400, error: '日期和时间不能为空' };
  }
  if (fields.start >= fields.end) {
    return { status: 400, error: '结束时间必须晚于开始时间' };
  }

  const conflict = store.bookings.some(
    (booking) =>
      booking.roomId === fields.roomId &&
      booking.date === fields.date &&
      overlaps(fields, booking),
  );
  if (conflict) {
    return { status: 409, error: '该时段与已有预订冲突' };
  }
  return null;
}
