import { expect, it, vi } from 'vitest'

const sdk = vi.hoisted(() => ({ dark: false, listener: undefined as ((d: boolean) => void) | undefined }))

vi.mock('@telegram-apps/sdk-react', () => ({
  init: () => {},
  themeParams: { mountSync: () => {} },
  bindThemeParamsCssVars: () => {},
  isThemeParamsDark: Object.assign(() => sdk.dark, {
    sub: (fn: (d: boolean) => void) => {
      sdk.listener = fn
    },
  }),
  miniApp: { mountSync: Object.assign(() => {}, { isAvailable: () => false }), ready: Object.assign(() => {}, { isAvailable: () => false }) },
}))

import { initTelegramTheme } from './telegramTheme'

it('follows a Telegram theme change while the app is open', () => {
  initTelegramTheme()
  expect(document.documentElement.dataset.theme).toBe('light')
  sdk.listener?.(true)
  expect(document.documentElement.dataset.theme).toBe('dark')
  sdk.listener?.(false)
  expect(document.documentElement.dataset.theme).toBe('light')
})
