import { mainButton, popup } from '@telegram-apps/sdk-react'
import { useEffect, useState } from 'react'

/** Plans up to this many days are "short" (the shortest plan has 31 days). */
export const SHORT_DAYS = 45

/**
 * Shows Telegram's MainButton while mounted and `visible`. Returns false outside Telegram:
 * the caller then renders an ordinary button.
 */
export function useMainButton(text: string, visible: boolean, enabled: boolean, onClick: () => void): boolean {
  // mount() throws outside Telegram; it is idempotent, so the initializer is safe to run twice.
  const [native] = useState(() => {
    try {
      mainButton.mount()
      return true
    } catch {
      return false
    }
  })
  useEffect(() => {
    if (!native || !visible) return
    mainButton.setParams({ text, isVisible: true, isEnabled: enabled })
    const off = mainButton.onClick(onClick)
    return () => {
      off()
      mainButton.setParams({ isVisible: false })
    }
  }, [native, text, visible, enabled, onClick])
  return native
}

/** Native confirmation (destructive action); window.confirm outside Telegram. */
export async function confirmAction(message: string, okText: string): Promise<boolean> {
  try {
    const id = await popup.open({ message, buttons: [{ id: 'ok', type: 'destructive', text: okText }, { type: 'cancel' }] })
    return id === 'ok'
  } catch {
    return window.confirm(message)
  }
}
