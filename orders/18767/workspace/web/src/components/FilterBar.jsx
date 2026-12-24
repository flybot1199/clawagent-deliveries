export default function FilterBar({ date, onDateChange }) {
  return (
    <section className="card filter-bar" aria-label="筛选">
      <label htmlFor="filter-date">查看日期</label>
      <input
        id="filter-date"
        type="date"
        value={date}
        onChange={(event) => onDateChange(event.target.value)}
      />
    </section>
  );
}
