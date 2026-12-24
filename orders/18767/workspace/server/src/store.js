import fs from 'node:fs';
import path from 'node:path';

function readJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

export function createStore(dataDir) {
  const rooms = readJson(path.join(dataDir, 'rooms.json'));
  const bookings = readJson(path.join(dataDir, 'bookings.json'));

  let seq = bookings.reduce((max, booking) => {
    const digits = Number(String(booking.id).replace(/\D/g, ''));
    return Number.isFinite(digits) ? Math.max(max, digits) : max;
  }, 0);

  return {
    rooms,
    bookings,
    findRoom(id) {
      return rooms.find((room) => room.id === id);
    },
    findBooking(id) {
      return bookings.find((booking) => booking.id === id);
    },
    nextBookingId() {
      seq += 1;
      return `b${seq}`;
    },
    addBooking(booking) {
      bookings.push(booking);
      return booking;
    },
  };
}
