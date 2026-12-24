import { createApp } from './app.js';
import { createStore } from './store.js';
import { DATA_DIR, HOST, PORT } from './config.js';

const store = createStore(DATA_DIR);
const app = createApp(store);

const server = app.listen(PORT, HOST, () => {
  const address = server.address();
  const actualPort = typeof address === 'object' && address ? address.port : PORT;
  console.log(`room-booking server listening on http://${HOST}:${actualPort}`);
  console.log(`data dir: ${DATA_DIR}`);
});
