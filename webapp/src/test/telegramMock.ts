import { mockTelegramEnv } from '@telegram-apps/sdk-react'

export const TEST_INIT_DATA =
  'query_id=AAA&user=%7B%22id%22%3A1%2C%22first_name%22%3A%22A%22%7D&auth_date=1700000000&signature=sig&hash=abc'

/** Pretends the page is opened inside Telegram, with TEST_INIT_DATA as raw initData. */
export function mockTelegram(raw = TEST_INIT_DATA) {
  const launchParams = new URLSearchParams({
    tgWebAppData: raw,
    tgWebAppVersion: '8.0',
    tgWebAppPlatform: 'tdesktop',
    tgWebAppThemeParams: '{}',
  })
  mockTelegramEnv({ launchParams })
}
