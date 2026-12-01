import { defineConfig, devices } from '@playwright/test';

// End-to-end checks on the production build (npm run build first), with the API and Turnstile mocked.
export default defineConfig({
  testDir: 'e2e',
  testMatch: '**/*.e2e.ts',
  timeout: 30_000,
  workers: 2,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:4331',
    ...devices['Desktop Chrome'],
  },
  webServer: {
    // --ignore-lock: a one-off foreground server that Playwright owns and stops, apart from any dev server
    command: 'npx astro preview --port 4331 --host 127.0.0.1 --ignore-lock',
    url: 'http://127.0.0.1:4331/',
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
