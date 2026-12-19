import { expect, test } from './fixtures'

const NOTE = 'моя нотатка'

test.use({ userOffset: 100 }) // own user: the counters below must start from zero

test('Bible: read, bookmark, search, counter once, navigation, translation switch', async ({
  tgPage: page,
  problems,
}, testInfo) => {
  let auth = ''
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/')) auth = r.headers()['authorization'] ?? auth
  })
  const me = async () => {
    const res = await page.request.get('/api/me', { headers: { authorization: auth } })
    return (await res.json()) as { chapters_read: number; reading_days: number }
  }

  // Genesis 1 through the UI; first read shows the onboarding card once.
  await page.goto('/bible')
  await page.locator('a[href="/bible/book/gn"]').click()
  await page.locator('a[href="/bible/read/gn/1"]').click()
  await expect(page.locator('.reader__card')).toBeVisible()
  await page.locator('.reader__close').click()
  await expect(page.locator('.reader__card')).toHaveCount(0)

  // Scroll down, long-press a verse, bookmark it with a note.
  const verse = page.locator('#v-20')
  await verse.scrollIntoViewIfNeeded()
  const box = (await verse.boundingBox())!
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
  await page.mouse.down()
  await page.waitForTimeout(700)
  await page.mouse.up()
  const sheet = page.getByRole('dialog')
  await expect(sheet).toBeVisible()
  await sheet.locator('textarea').fill(NOTE)
  await sheet.locator('.sheet__btn').first().click()
  await expect(sheet.getByRole('status')).toBeVisible()
  await sheet.locator('.sheet__close').click()

  // The bookmark is listed with its note.
  await page.goto('/bible')
  await page.locator('a[href="/bible/bookmarks"]').click()
  await expect(page.getByText(NOTE)).toBeVisible()

  // Second open of the same chapter: still one chapter, one day, no onboarding.
  await page.goto('/bible/read/gn/1')
  await expect(page.locator('#v-1')).toBeVisible()
  await expect.poll(async () => (await me()).chapters_read).toBe(1)
  expect((await me()).reading_days).toBe(1)
  await expect(page.locator('.reader__card')).toHaveCount(0)

  // Search: open a result, the verse is highlighted.
  await page.goto('/bible/search')
  await page.locator('input[type="search"]').fill('любов')
  const hit = page.locator('a.search__hit').first()
  await expect(hit).toBeVisible()
  await hit.click()
  await expect(page).toHaveURL(/\?v=\d+/)
  await expect(page.locator('.reader__verse--hit')).toBeVisible()

  // Last chapter of Genesis: next arrow leads to Exodus 1.
  await page.goto('/bible/read/gn/50')
  await expect(page.locator('#v-1')).toBeVisible()
  await page.locator('a.reader__arrow[aria-label]').last().click()
  await expect(page).toHaveURL((u) => u.pathname === '/bible/read/ex/1')

  // Joel 4 exists in uk_ogienko only: switching translation falls back to the book list.
  await page.goto('/bible/read/jl/4')
  await expect(page.locator('#v-1')).toBeVisible()
  await page.locator('select.reader__select').selectOption('uk_kulish')
  await expect(page).toHaveURL((u) => u.pathname === '/bible')
  await expect(page.getByRole('status')).toBeVisible()

  // Expected noise: our own page.goto aborts in-flight requests; the missing chapter is a 404 by design.
  const expected = ['ERR_ABORTED', '/uk_kulish/jl/4', 'status of 404']
  expect(
    problems.filter((p) => !expected.some((e) => p.includes(e))),
    testInfo.project.name,
  ).toEqual([])
})
