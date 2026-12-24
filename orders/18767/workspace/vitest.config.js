import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'node',
    include: ['server/test/**/*.test.js', 'web/test/**/*.test.{js,jsx}'],
    restoreMocks: true,
  },
});
