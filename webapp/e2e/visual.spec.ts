import { expect, test } from './fixtures'
import { SCREENS } from './screens'

// Stage 7: visual regressions of every screen in both themes. Local only (owner's decision):
// baselines depend on the machine's fonts, so CI skips this file (playwright.config.ts).
// Update after an intended change: `pnpm e2e:visual --update-snapshots`, then look at the diff.

test.use({ userOffset: 800 })

// Content that changes with the date or the hour: greeting, verse/wisdom of the day, prayer of the day.
const DAILY = '.home h1, .home-card, .prayer-card'

for (const screen of SCREENS) {
  test(`visual: ${screen.name}`, async ({ tgPage: page }) => {
    await page.goto(screen.path)
    await page.waitForLoadState('networkidle')
    await expect(page).toHaveScreenshot(`${screen.name}.png`, {
      fullPage: true,
      animations: 'disabled',
      maxDiffPixelRatio: 0.01,
      mask: [page.locator(DAILY)],
    })
  })
}
