import path from 'node:path';
import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const nm = (pkg: string) => path.resolve(__dirname, 'node_modules', pkg);

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@maps': path.resolve(__dirname, '../maps/src'),
      react: nm('react'),
      'react-dom': nm('react-dom'),
      leaflet: nm('leaflet'),
      'react-leaflet': nm('react-leaflet'),
      vitest: nm('vitest'),
      '@testing-library/react': nm('@testing-library/react'),
      '@testing-library/jest-dom': nm('@testing-library/jest-dom'),
      '@testing-library/user-event': nm('@testing-library/user-event'),
    },
  },
  server: {
    port: 5174,
    fs: {
      allow: ['..'],
    },
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8020',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./tests/setup.ts'],
    include: ['./tests/**/*.test.{ts,tsx}', '../maps/tests/**/*.test.{ts,tsx}'],
  },
});
