import { expect, test } from './fixtures'

test.use({ userOffset: 200 }) // own user: no reading position at the start

test('Home: verse of the day, bookmark, continue reading after opening a chapter', async ({ tgPage: page, problems }, testInfo) => {
  await page.goto('/')
  const verse = page.locator(".home-verse")
  await expect(verse.locator('blockquote')).toBeVisible()
  await expect(page.locator('.home-continue')).toHaveCount(0)
  await expect(page.getByText(/ассистент|собеседник|pastor/i)).toHaveCount(0)
  await verse.scrollIntoViewIfNeeded()
  await testInfo.attach('home-verse', { body: await page.screenshot({ fullPage: true }), contentType: 'image/png' })

  // The photo really loaded (not a 404): the background image request succeeded.
  const bg = await verse.evaluate((el) => getComputedStyle(el).backgroundImage)
  expect(bg).toMatch(/\/img\/verse-bg-[1-7]\.webp/)
  const img = await page.request.get(bg.match(/\/img\/verse-bg-[1-7]\.webp/)![0])
  expect(img.status()).toBe(200)

  await verse.getByRole('button').first().click()
  await expect(verse.getByRole('button').first()).toBeDisabled()
  await page.waitForLoadState('networkidle') // bookmark list refetch finishes before we navigate

  // Open a chapter in the Bible, come back: the continue card leads to it.
  await page.goto('/bible/read/ps/23')
  await expect(page.locator('#v-1')).toBeVisible()
  await page.waitForLoadState('networkidle') // prefetch and the read mark finish before we leave
  await page.goto('/')
  const cont = page.locator('.home-continue a')
  await expect(cont).toHaveAttribute('href', /\/bible\/read\/ps\/23/)
  expect(problems).toEqual([])
})
