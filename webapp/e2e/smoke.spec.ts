import { expect, test } from './fixtures'

const TABS = ['/bible', '/plans', '/prayers', '/pastor', '/profile', '/'] as const

test('Mini App opens in Telegram theme and tabs work', async ({
  tgPage: page,
  theme,
  problems,
}, testInfo) => {
  await page.goto('/')

  await expect(page.getByText('Анна')).toBeVisible()
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme.name)
  const rootBg = await page.evaluate(() =>
    getComputedStyle(document.documentElement).getPropertyValue('--tg-theme-bg-color').trim(),
  )
  expect(rootBg).toBe(theme.bgColor)
  if (theme.name === 'dark') {
    const bodyBg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor)
    // #1c1438 — фирменный тёмный фон (--color-bg) из дизайн-токенов, а не --tg-theme-bg-color.
    expect(bodyBg).toBe('rgb(28, 20, 56)')
  }

  const links = page.locator('nav a')
  await expect(links).toHaveCount(6)
  for (const link of await links.all()) {
    const box = await link.boundingBox()
    expect(box!.width).toBeGreaterThanOrEqual(44)
    expect(box!.height).toBeGreaterThanOrEqual(44)
  }

  for (const [i, path] of TABS.entries()) {
    await links.nth(i === 5 ? 0 : i + 1).click()
    await expect(page).toHaveURL((url) => url.pathname === path)
  }

  expect(problems, testInfo.project.name).toEqual([])
})

test.describe('Telegram theme wins over the browser preference', () => {
  // Opposite OS scheme: only the Telegram themeParams may decide data-theme.
  test.use({ colorScheme: 'dark' })
  test('light themeParams stay light under prefers-color-scheme: dark', async ({
    tgPage: page,
    theme,
  }) => {
    test.skip(theme.name !== 'light', 'checked once, in the light project')
    await page.goto('/')
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  })
})
