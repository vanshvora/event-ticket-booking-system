import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:5173', channel: process.env.E2E_BROWSER || 'msedge' },
  webServer: [
    {
      command: `"${process.env.E2E_PYTHON || 'python'}" -B e2e/backend.py`,
      url: 'http://127.0.0.1:8765/api/auth/register',
      timeout: 45000,
      reuseExistingServer: false,
    },
    {
      command: process.env.E2E_PREVIEW === '1'
        ? 'npm run preview -- --port 5173 --strictPort'
        : 'npm run dev -- --port 5173 --strictPort',
      url: 'http://127.0.0.1:5173',
      env: { API_PROXY_TARGET: 'http://127.0.0.1:8765' },
      reuseExistingServer: false,
    },
  ],
})
