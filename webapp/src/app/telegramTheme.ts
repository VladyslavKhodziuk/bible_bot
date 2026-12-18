import {
  bindThemeParamsCssVars,
  init,
  isThemeParamsDark,
  miniApp,
  themeParams,
} from '@telegram-apps/sdk-react'

/** Binds Telegram themeParams to --tg-theme-* and sets data-theme; a no-op outside Telegram. */
export function initTelegramTheme(): void {
  let dark = window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false
  try {
    init()
    themeParams.mountSync()
    bindThemeParamsCssVars()
    dark = isThemeParamsDark()
    if (miniApp.mountSync.isAvailable()) miniApp.mountSync()
    if (miniApp.ready.isAvailable()) miniApp.ready()
  } catch {
    // not inside Telegram: keep the browser preference
  }
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
}
