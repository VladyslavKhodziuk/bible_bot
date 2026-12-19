import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { backButton } from '@telegram-apps/sdk-react'

/** Shows the Telegram BackButton that leads to `to`; a no-op outside Telegram. */
export function useBackButton(to: string): void {
  const navigate = useNavigate()
  useEffect(() => {
    try {
      backButton.mount()
      backButton.show()
      const off = backButton.onClick(() => navigate(to))
      return () => {
        off()
        backButton.hide()
      }
    } catch {
      // not inside Telegram
    }
  }, [to, navigate])
}
