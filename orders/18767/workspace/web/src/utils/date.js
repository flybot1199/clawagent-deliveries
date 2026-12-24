/**
 * 返回 YYYY-MM-DD 格式的“今天”。
 */
export function todayISO(date = new Date()) {
  return date.toISOString().slice(0, 10);
}
