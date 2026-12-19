import { useState } from 'react'
import type { MeOut } from '../../api/me'
import { useUpdateSettings } from '../../api/profile'
import { useT } from '../../i18n/useT'

const flag = (zone: string) => `profile.tzAsked.${zone}`

/** Asks once per browser zone; never changes the saved zone without a tap. */
export function TimezoneOffer({ me }: { me: MeOut }) {
  const t = useT()
  const update = useUpdateSettings()
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone
  const [hidden, setHidden] = useState(() => !zone || localStorage.getItem(flag(zone)) !== null)
  if (hidden || zone === me.timezone) return null
  const close = () => {
    localStorage.setItem(flag(zone), '1')
    setHidden(true)
  }
  return (
    <aside className="profile__offer" role="status">
      <strong>{t('app.profile.tz_offer_title', { tz: zone })}</strong>
      <p>{t('app.profile.tz_offer_text', { current: me.timezone })}</p>
      <div className="profile__actions">
        <button className="profile__btn tap" disabled={update.isPending} onClick={() => update.mutate({ timezone: zone }, { onSuccess: close })}>
          {t('app.profile.tz_offer_yes')}
        </button>
        <button className="profile__btn profile__btn--ghost tap" onClick={close}>
          {t('app.profile.tz_offer_no')}
        </button>
      </div>
      {update.isError && <p role="alert">{t('app.error.generic')}</p>}
    </aside>
  )
}
