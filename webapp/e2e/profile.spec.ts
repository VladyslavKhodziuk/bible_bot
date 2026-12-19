import { expect, test } from './fixtures'

test.use({ userOffset: 500 }) // own user: untouched settings and no plan history

test('Profile: language, timezone offer, notification time, feedback, plan history', async ({ tgPage: page, problems }) => {
  let auth = ''
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/')) auth = r.headers()['authorization'] ?? auth
  })
  const h = () => ({ authorization: auth })
  const get = async (path: string) => (await page.request.get(path, { headers: h() })).json()
  const post = (path: string) => page.request.post(path, { headers: h() })
  const pressMainButton = () =>
    page.evaluate(() => {
      const w = window as unknown as { TelegramGameProxy?: { receiveEvent: (t: string, d: unknown) => void } }
      w.TelegramGameProxy!.receiveEvent('main_button_pressed', '')
    })

  await page.goto('/profile')
  await expect(page.locator('.profile__stats')).toBeVisible()

  // The browser zone differs from the saved one: it is only offered, never applied; "not now" is remembered.
  const before = (await get('/api/me')).timezone
  const offer = page.locator('.profile__offer')
  if (await offer.isVisible()) {
    await offer.getByRole('button').nth(1).click()
    await expect(offer).toHaveCount(0)
    expect((await get('/api/me')).timezone).toBe(before)
    await page.reload()
    await expect(page.locator('.profile__stats')).toBeVisible()
    await expect(offer).toHaveCount(0)
  }

  // Notification time: any HH:MM is saved.
  await page.locator('input[type="time"]').first().fill('07:30')
  await expect.poll(async () => (await get('/api/me')).notification_time).toBe('07:30')

  // Language switch: the interface changes right away and the server remembers it.
  const title = await page.locator('.profile h2').first().textContent()
  await page.locator('.profile__select').first().selectOption('en')
  await expect.poll(async () => (await get('/api/me')).lang).toBe('en')
  await expect(page.locator('.profile h2').first()).not.toHaveText(title ?? '')

  // Feedback goes through the native MainButton; too-short text is not sent.
  await page.goto('/profile/feedback/idea')
  await page.locator('textarea').fill('Please add dark mode')
  await pressMainButton()
  await expect(page.getByRole('status')).toBeVisible()
  await expect(page).toHaveURL(/\/profile$/)

  // History: an abandoned plan appears and can be resumed.
  const plans = await get('/api/plans')
  const started = await (await post(`/api/plans/${plans.catalog[0].id}/start`)).json()
  await post(`/api/plans/progress/${started.id}/abandon`)
  await page.goto('/profile/history')
  await expect(page.locator('.profile__card')).toHaveCount(1)
  await page.locator('.profile__card button').click()
  await expect(page).toHaveURL(/\/plans$/)
  expect((await get('/api/plans')).active).toHaveLength(1)

  await page.waitForLoadState('networkidle')
  expect(problems).toEqual([])
})
