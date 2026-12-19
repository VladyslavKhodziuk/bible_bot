import { expect, test } from './fixtures'

test.use({ userOffset: 300 }) // own user: no plans and a zero counter at the start

test('Plans: start two, mark a day in each, counter grows once, limit at 3, Home continues the last one', async ({
  tgPage: page,
  problems,
}) => {
  let auth = ''
  page.on('request', (r) => {
    if (new URL(r.url()).pathname.startsWith('/api/')) auth = r.headers()['authorization'] ?? auth
  })
  const api = async (method: 'get' | 'post', path: string) =>
    (await page.request[method](path, { headers: { authorization: auth } }))
  // Inside the Telegram mock "Mark day" is the native MainButton: press it like Telegram does.
  const pressMainButton = () =>
    page.evaluate(() => {
      const w = window as unknown as { TelegramGameProxy?: { receiveEvent: (t: string, d: unknown) => void } }
      w.TelegramGameProxy!.receiveEvent('main_button_pressed', '')
    })
  const meDays = async () => ((await (await api('get', '/api/me')).json()) as { reading_days: number }).reading_days

  // Start the first plan through the UI.
  await page.goto('/plans')
  await page.locator('a[href="/plans/nt_30"]').click()
  await page.locator('.plans__btn').click()
  await expect(page).toHaveURL(/\/plans\/progress\/\d+/)
  await expect(page.locator('.progress__readings')).toBeVisible() // MainButton is wired once the plan has loaded

  // Mark the day: the screen switches to "all read for today" and the counter shows 1 day.
  await pressMainButton()
  await expect(page.getByRole('status').filter({ hasText: /./ }).first()).toBeVisible()
  await expect.poll(meDays).toBe(1)

  // Second plan: marking a day the same calendar day does not grow the counter again.
  await page.goto('/plans')
  await page.locator('a[href="/plans/psalms_30"]').click()
  await page.locator('.plans__btn').click()
  await expect(page).toHaveURL(/\/plans\/progress\/\d+/)
  await expect(page.locator('.progress__readings')).toBeVisible() // MainButton is wired once the plan has loaded
  await pressMainButton()
  await expect(page.locator('.progress').getByRole('status').first()).toBeVisible()

  // A push button opens the app straight on the progress screen (web_app URL with a path).
  const progressUrl = page.url()
  await page.goto(progressUrl)
  await expect(page.locator('.progress').getByRole('status').first()).toBeVisible()
  expect((await (await api('get', '/api/plans')).json()).active.filter((p: { completed_today: boolean }) => p.completed_today)).toHaveLength(2)
  expect(await meDays()).toBe(1)

  // Third plan via the API, the fourth is refused.
  expect((await api('post', '/api/plans/proverbs_31/start')).status()).toBe(201)
  const fourth = await api('post', '/api/plans/life_of_jesus/start')
  expect(fourth.status()).toBe(409)
  expect(await fourth.json()).toEqual({ error: 'limit_exceeded', detail: '3' })

  // Both marked plans appear on the list with progress; Home continues the last touched (psalms).
  await page.goto('/plans')
  await expect(page.locator('.plans__list').first().locator('li')).toHaveCount(3)
  await page.goto('/')
  await expect(page.locator('.home-continue')).toBeVisible()
  await page.waitForLoadState('networkidle')
  expect(problems).toEqual([])
})
