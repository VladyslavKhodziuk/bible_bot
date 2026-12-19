import { createHmac } from 'node:crypto'
import { test as base, type Page } from '@playwright/test'

/**
 * Telegram mock for e2e. The app runs its real code path: `init()` from
 * @telegram-apps/sdk-react. In a real mobile Telegram the SDK finds
 * `window.TelegramWebviewProxy.postEvent` (the native bridge) and launch params
 * in the URL hash. We reproduce exactly that:
 *  - addInitScript defines `TelegramWebviewProxy = { postEvent() {} }`;
 *  - the page opens with `#tgWebAppData=<signed initData>&tgWebAppVersion=8.0
 *    &tgWebAppPlatform=android&tgWebAppThemeParams=<json>`.
 * The initData carries a `signature` field, as real Telegram always does (the SDK
 * refuses launch params without it) and is HMAC-signed with the same test bot token
 * as scripts/e2e_server.py (E2E_BOT_TOKEN).
 */

export const E2E_BOT_TOKEN = process.env.E2E_BOT_TOKEN ?? '123456:E2E-TOKEN'

export type ThemeName = 'light' | 'dark'

export const THEMES: Record<ThemeName, { name: ThemeName; bgColor: string; params: object }> = {
  light: {
    name: 'light',
    bgColor: '#ffffff',
    params: {
      bg_color: '#ffffff',
      text_color: '#000000',
      hint_color: '#999999',
      link_color: '#2481cc',
      button_color: '#2481cc',
      button_text_color: '#ffffff',
      secondary_bg_color: '#f0f0f0',
    },
  },
  dark: {
    name: 'dark',
    bgColor: '#17212b',
    params: {
      bg_color: '#17212b',
      text_color: '#f5f5f5',
      hint_color: '#708499',
      link_color: '#6ab3f3',
      button_color: '#5288c1',
      button_text_color: '#ffffff',
      secondary_bg_color: '#232e3c',
    },
  },
}

/** Same algorithm as tests/helpers/signing.py: HMAC over sorted `k=v` lines, hash excluded. */
export function signInitData(user: object, authDate: number): string {
  const fields: Record<string, string> = {
    user: JSON.stringify(user),
    auth_date: String(authDate),
    signature: 'e2e-signature',
  }
  const check = Object.keys(fields)
    .sort()
    .map((k) => `${k}=${fields[k]}`)
    .join('\n')
  const secret = createHmac('sha256', 'WebAppData').update(E2E_BOT_TOKEN).digest()
  const hash = createHmac('sha256', secret).update(check).digest('hex')
  return new URLSearchParams({ ...fields, hash }).toString()
}

// Per-project user ids: the projects run in parallel against one server, so each theme
// gets its own user and the two projects never share (or overwrite) user state.
const USER_IDS: Record<ThemeName, number> = { light: 42, dark: 43 }

type Options = { themeName: ThemeName; userOffset: number; langCode: string }
type Fixtures = {
  theme: (typeof THEMES)[ThemeName]
  /** Page with the Telegram mock installed; `/` navigations carry the launch params. */
  tgPage: Page
  /** Console errors and failed/non-2xx /api requests seen during the test. */
  problems: string[]
}

export const test = base.extend<Options & Fixtures>({
  themeName: ['light', { option: true }],
  // Specs run in parallel: a spec with its own counters/throttle bucket needs its own user.
  userOffset: [0, { option: true }],
  // Telegram language_code of the user; it picks the UI language on first visit.
  langCode: ['uk', { option: true }],
  theme: async ({ themeName }, use) => {
    await use(THEMES[themeName])
  },
  // eslint-disable-next-line no-empty-pattern -- Playwright requires a destructured first arg
  problems: async ({}, use) => {
    await use([])
  },
  tgPage: async ({ page, theme, themeName, userOffset, langCode, problems }, use) => {
    const launch = new URLSearchParams({
      tgWebAppData: signInitData(
        { id: USER_IDS[themeName] + userOffset, first_name: 'Анна', language_code: langCode },
        Math.floor(Date.now() / 1000),
      ),
      tgWebAppVersion: '8.0',
      tgWebAppPlatform: 'android',
      tgWebAppThemeParams: JSON.stringify(theme.params),
    }).toString()

    await page.addInitScript(() => {
      ;(window as unknown as { TelegramWebviewProxy: object }).TelegramWebviewProxy = {
        postEvent() {},
      }
    })
    page.on('console', (m) => {
      if (m.type() === 'error') problems.push(`console: ${m.text()}`)
    })
    page.on('requestfailed', (r) => {
      // A navigation cancels in-flight loads (images, lists): that is not an app problem.
      if (r.failure()?.errorText === 'net::ERR_ABORTED') return
      problems.push(`requestfailed: ${r.url()} ${r.failure()?.errorText}`)
    })
    page.on('response', (r) => {
      if (new URL(r.url()).pathname.startsWith('/api') && !r.ok()) {
        problems.push(`api ${r.status()}: ${r.url()}`)
      }
    })

    // Real Telegram opens the Mini App URL with the launch params in the hash.
    const goto = page.goto.bind(page)
    page.goto = (url, options) => goto(`${url}#${launch}`, options)
    await use(page)
  },
})

export { expect } from '@playwright/test'
