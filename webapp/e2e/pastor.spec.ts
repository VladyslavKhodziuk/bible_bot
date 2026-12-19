import { expect, test } from './fixtures'

test.use({ userOffset: 600 }) // own user: zero attempts and no consent at the start

test('Pastor: consent, answer, crisis card, limit of three', async ({ tgPage: page, problems }) => {
  const input = page.getByRole('textbox')
  const send = page.locator('.pastor__send')
  const ask = async (text: string) => {
    await input.fill(text)
    await send.click()
  }

  await page.goto('/pastor')
  // Six tabs fit a 375 px screen: no label is clipped.
  const clipped = await page
    .locator('.tabbar__item span')
    .evaluateAll((els) => els.filter((e) => e.scrollWidth > e.clientWidth).length)
  expect(clipped).toBe(0)
  // Consent comes first; the chat is hidden until it is accepted.
  await expect(page.locator('.pastor__consent')).toBeVisible()
  await expect(input).toHaveCount(0)
  await page.locator('.pastor__consent .pastor__send').click()
  await expect(input).toBeVisible()

  // An ordinary question: the answer appears, two attempts are left.
  await ask('Как молиться вечером?')
  await expect(page.locator('.pastor__bubble').filter({ hasText: 'Тестовый ответ.' })).toHaveCount(1)
  await expect(page.locator('.pastor__crisis')).toHaveCount(0)
  await expect(page.locator('.pastor__hint')).toContainText('2')

  // History survives a reload.
  await page.reload()
  await expect(page.locator('.pastor__bubble').filter({ hasText: 'Тестовый ответ.' })).toHaveCount(1)

  // A crisis answer shows the help card.
  await ask('У меня кризис, мне очень тяжело')
  await expect(page.locator('.pastor__crisis')).toHaveCount(1)
  await expect(page.locator('.pastor__crisis')).toContainText('7333')

  // The third question uses the last attempt; then the field is locked.
  await ask('Что значит прощение?')
  await expect(page.locator('.pastor__bubble').filter({ hasText: 'Тестовый ответ.' })).toHaveCount(3)
  await expect(input).toBeDisabled()
  await expect(send).toBeDisabled()
  expect(problems).toEqual([])
})
