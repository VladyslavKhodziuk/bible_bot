import { defineConfig, devices } from '@playwright/test'
import type { ThemeName } from './e2e/fixtures'

const PORT = 8090
// В CI venv нет: интерпретатор задаётся через E2E_PYTHON.
const PYTHON = process.env.E2E_PYTHON ?? '../venv/bin/python'

export default defineConfig<{ themeName: ThemeName; userOffset: number }>({
  testDir: './e2e',
  // Screenshot baselines depend on local fonts: visual regressions run only locally (`pnpm e2e:visual`).
  testIgnore: process.env.CI ? ['visual.spec.ts'] : [],
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    viewport: { width: 375, height: 812 },
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'mobile-light',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 375, height: 812 },
        themeName: 'light',
      },
    },
    {
      name: 'mobile-dark',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 375, height: 812 },
        themeName: 'dark',
      },
    },
  ],
  webServer: {
    command: `${PYTHON} ../scripts/e2e_server.py`,
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
})
