import { expect, test } from './fixtures'

test.use({ userOffset: 400 }) // own user: zero prayer counter and no requests at the start

test('Prayers: amen counts once, request lifecycle, favorites', async ({ tgPage: page, problems }) => {
  let auth = ''
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/')) auth = r.headers()['authorization'] ?? auth
  })
  const get = async (path: string) => (await page.request.get(path, { headers: { authorization: auth } })).json()
  // Inside the Telegram mock "Add" and "Save" are the native MainButton: press it like Telegram does.
  const pressMainButton = () =>
    page.evaluate(() => {
      const w = window as unknown as { TelegramGameProxy?: { receiveEvent: (t: string, d: unknown) => void } }
      w.TelegramGameProxy!.receiveEvent('main_button_pressed', '')
    })

  // Amen: the counter grows to 1, a second visit shows "already" instead of the button.
  await page.goto('/prayers')
  await expect(page.locator('.prayer-card__text')).toBeVisible()
  await page.locator('.prayers__btn:not(.prayers__btn--ghost)').first().click()
  await expect.poll(async () => (await get('/api/me')).prayer_days).toBe(1)
  await page.reload()
  await expect(page.locator('.prayer-card__text')).toBeVisible()
  await expect(page.getByRole('status').first()).toBeVisible()
  expect((await get('/api/me')).prayer_days).toBe(1)

  // Favorite from the card; it shows up on the Favorites tab.
  await page.locator('.prayer-card button[aria-pressed]').click()
  await expect.poll(async () => (await get('/api/prayers/favorites')).items.length).toBe(1)
  await page.locator('.prayers__seg').first().locator('button').nth(2).click()
  await expect(page.locator('.prayer-card')).toHaveCount(1)

  // My requests: add through MainButton -> editor -> MainButton.
  await page.locator('.prayers__seg').first().locator('button').nth(1).click()
  await expect(page.getByRole('searchbox')).toBeVisible()
  await pressMainButton()
  await expect(page).toHaveURL(/\/prayers\/requests\/new/)
  await page.locator('.prayers__field input').fill('За родину')
  await page.locator('.prayers__field .prayers__chip').nth(1).click() // first real tag: family
  await expect(page.locator('.prayers__field .prayers__chip[aria-pressed="true"]')).toHaveCount(1)
  await pressMainButton()
  await expect(page).toHaveURL(/\/prayers\?tab=mine/)
  await expect(page.locator('.prayer-row')).toHaveCount(1)

  // Search finds it, a miss hides it.
  await page.getByRole('searchbox').fill('нема такого')
  await expect(page.locator('.prayer-row')).toHaveCount(0)
  await page.getByRole('searchbox').fill('РОДИН')
  await expect(page.locator('.prayer-row')).toHaveCount(1)

  // The checkbox moves it to "answered".
  await page.locator('.prayer-row__check').click()
  await expect(page.locator('.prayer-row')).toHaveCount(0)
  await page.locator('.prayers__seg').nth(1).locator('button').nth(1).click()
  await expect(page.locator('.prayer-row')).toHaveCount(1)

  // Delete from the editor.
  await page.locator('.prayer-row__body').click()
  await page.locator('.prayers__btn--danger').click()
  // The native confirmation popup: answer it like Telegram does (button id "ok").
  await page.evaluate(() => {
    const w = window as unknown as { TelegramGameProxy?: { receiveEvent: (t: string, d: unknown) => void } }
    w.TelegramGameProxy!.receiveEvent('popup_closed', { button_id: 'ok' })
  })
  await expect(page).toHaveURL(/\/prayers\?tab=mine/)
  expect((await get('/api/prayers/requests')).items).toHaveLength(0)

  await page.waitForLoadState('networkidle')
  expect(problems).toEqual([])
})
