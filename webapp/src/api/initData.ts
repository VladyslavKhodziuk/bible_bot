import { retrieveRawInitData } from '@telegram-apps/sdk-react'

/** Raw initData from Telegram launch params; '' outside Telegram (the SDK throws there). */
export function getInitDataRaw(): string {
  try {
    return retrieveRawInitData() ?? ''
  } catch {
    return ''
  }
}
