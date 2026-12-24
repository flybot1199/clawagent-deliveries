import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

const verifierDir = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(verifierDir, '..');

export default defineConfig({
  root: projectRoot,
  plugins: [react()],
  cacheDir: path.join(verifierDir, '.vite-cache'),
  test: {
    environment: 'node',
    include: ['__verifier__/tests/**/*.test.{js,jsx}'],
    testTimeout: 30000,
    hookTimeout: 30000,
    restoreMocks: true,
    fileParallelism: false,
    pool: 'forks',
    poolOptions: {
      forks: {
        singleFork: true,
      },
    },
  },
});
