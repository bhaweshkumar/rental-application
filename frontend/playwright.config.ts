import { defineConfig, devices } from '@playwright/test'

// Ports: dev 5173 + backend 8000 (main), preview 4173 -> backend 8000, restart project 5174 -> backend 8100
// (started and restarted by e2e/restart.spec.ts itself). All use throwaway SQLite files under /tmp.
// workers: 1 keeps timing measurements stable and the shared backend DB simple.
export default defineConfig({
  testDir: './e2e',
  timeout: 60 * 1000,
  expect: { timeout: 5000 },
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: process.env.CI ? 'html' : 'list',
  use: { trace: 'on-first-retry' },
  projects: [
    {
      name: 'chromium',
      testIgnore: ['restart.spec.ts', 'decision-restart.spec.ts'],
      use: { ...devices['Desktop Chrome'], baseURL: 'http://127.0.0.1:5173' },
    },
    {
      // Production build served by `vite preview`.
      name: 'preview',
      testMatch: ['timings.spec.ts', 'dbpath.spec.ts'], // same specs as chromium, against the production build
      use: { ...devices['Desktop Chrome'], baseURL: 'http://127.0.0.1:4173' },
    },
    {
      name: 'restart',
      testMatch: ['restart.spec.ts', 'decision-restart.spec.ts'],
      use: { ...devices['Desktop Chrome'], baseURL: 'http://127.0.0.1:5174' },
    },
  ],
  webServer: [
    {
      command: 'npm run dev',
      url: 'http://127.0.0.1:5173',
      reuseExistingServer: !process.env.CI,
    },
    {
      // Throwaway SQLite DB so e2e never touches backend/rental_platform.db.
      command:
        'rm -f /tmp/rental-e2e.db && DEPLOYMENT_MODE=local LOCAL_AUTH_DISABLED=true DATABASE_URL=sqlite:////tmp/rental-e2e.db .venv/bin/python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000',
      cwd: '../backend',
      url: 'http://127.0.0.1:8000/api/v1/evaluations',
      reuseExistingServer: !process.env.CI,
    },
    {
      command: 'npx vite build --outDir dist-e2e && npx vite preview --outDir dist-e2e --host 127.0.0.1 --port 4173 --strictPort',
      url: 'http://127.0.0.1:4173',
      reuseExistingServer: !process.env.CI,
      timeout: 120 * 1000,
    },
    {
      command: 'VITE_PORT=5174 API_PROXY_TARGET=http://127.0.0.1:8100 npm run dev -- --bypass-lock', // second dev server for this project
      url: 'http://127.0.0.1:5174',
      reuseExistingServer: !process.env.CI,
    },
  ],
})
