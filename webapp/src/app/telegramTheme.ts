import {
  bindThemeParamsCssVars,
  init,
  isThemeParamsDark,
  miniApp,
  themeParams,
} from '@telegram-apps/sdk-react'

function setTheme(dark: boolean): void {
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
}

/** Binds Telegram themeParams to --tg-theme-* and keeps data-theme in step; a no-op outside Telegram. */
export function initTelegramTheme(): void {
  let dark = window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false
  try {
    init()
    themeParams.mountSync()
    bindThemeParamsCssVars()
    dark = isThemeParamsDark()
    isThemeParamsDark.sub(setTheme) // the user switches the Telegram theme with the app open
    if (miniApp.mountSync.isAvailable()) miniApp.mountSync()
    if (miniApp.ready.isAvailable()) miniApp.ready()
  } catch {
    // not inside Telegram: keep the browser preference
  }
  setTheme(dark)
}
