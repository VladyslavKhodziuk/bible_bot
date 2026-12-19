import { requestWriteAccess, retrieveLaunchParams } from '@telegram-apps/sdk-react'

const ASKED_KEY = 'bw.writeAccessAsked'

/**
 * Asks Telegram to let the bot write to the user: without it a user who opened the app
 * without /start gets no pushes. A no-op if already allowed, outside Telegram, or on refusal.
 */
export async function askWriteAccess(): Promise<void> {
  try {
    if (retrieveLaunchParams().tgWebAppData?.user?.allows_write_to_pm) return
    if (!requestWriteAccess.isAvailable()) return
    await requestWriteAccess()
  } catch {
    // refused, not inside Telegram or a request already open: nothing to do
  }
}

/** The same, but only on the first launch on this device. */
export async function askWriteAccessOnce(): Promise<void> {
  if (localStorage.getItem(ASKED_KEY)) return
  localStorage.setItem(ASKED_KEY, '1')
  await askWriteAccess()
}
