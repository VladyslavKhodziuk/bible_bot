import { expect, test } from './fixtures'

// The tab bar floats: a pill with a gap from the screen edges, labels not clipped, content not hidden under it.
for (const [lang, offset] of [
  ['uk', 900],
  ['es', 910],
] as const) {
  test.describe(lang, () => {
    test.use({ langCode: lang, userOffset: offset })

    test(`floating tab bar (${lang})`, async ({ tgPage: page, problems }) => {
      await page.goto('/profile')
      const bar = page.locator('.tabbar')
      await expect(bar).toBeVisible()
      const box = (await bar.boundingBox())!
      const vp = page.viewportSize()!
      expect(box.x).toBeGreaterThanOrEqual(8)
      expect(vp.width - (box.x + box.width)).toBeGreaterThanOrEqual(8)
      expect(vp.height - (box.y + box.height)).toBeGreaterThanOrEqual(8)

      const clipped = await page
        .locator('.tabbar__item span')
        .evaluateAll((els) => els.filter((e) => e.scrollWidth > e.clientWidth).length)
      expect(clipped).toBe(0)

      // Scrolled to the end, the content (without its bottom padding) ends above the bar.
      await expect(page.locator('.profile')).toBeVisible()
      await page.waitForLoadState('networkidle')
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
      const lastBottom = await page.locator('.app__content').evaluate((el) => {
        const r = el.getBoundingClientRect()
        return r.bottom - parseFloat(getComputedStyle(el).paddingBottom)
      })
      expect(lastBottom).toBeLessThanOrEqual(box.y)
      expect(problems).toEqual([])
    })
  })
}
