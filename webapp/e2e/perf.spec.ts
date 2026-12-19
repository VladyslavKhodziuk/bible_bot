import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'

// Stage 7: "time to interactive on a mid phone < 2 s" (roadmap). No Lighthouse (owner's decision):
// CPU 4x slower and a fast-3G-like network via CDP, cold cache, from goto to usable content.

test.use({ userOffset: 900 })

async function midPhone(page: Page) {
  const cdp = await page.context().newCDPSession(page)
  await cdp.send('Network.enable')
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true })
  await cdp.send('Network.emulateNetworkConditions', {
    offline: false,
    latency: 150,
    downloadThroughput: 1.6e6 / 8,
    uploadThroughput: 750e3 / 8,
  })
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
}

test('home is interactive under 2s on a mid phone', async ({ tgPage: page }) => {
  test.fail(true, 'PERF-1: no gzip, ~3.0 s (docs/audit/2026-12-19-stage-7-findings.md)')
  await midPhone(page)
  const start = Date.now()
  await page.goto('/')
  await expect(page.locator('.home-verse').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.locator('.tabbar__item').first()).toBeVisible()
  const ms = Date.now() - start
  test.info().annotations.push({ type: 'home ms', description: String(ms) })
  expect(ms).toBeLessThan(2000)
})

test('longest chapter (Psalm 119) renders on a mid phone', async ({ tgPage: page }) => {
  await midPhone(page)
  const start = Date.now()
  await page.goto('/bible/read/ps/119')
  await expect(page.locator('.reader__num').first()).toBeVisible({ timeout: 15_000 })
  const ms = Date.now() - start
  test.info().annotations.push({ type: 'psalm 119 ms', description: String(ms) })
  // No threshold in the roadmap for the reader: the number goes to the findings table.
  expect(ms).toBeLessThan(15_000)
})
