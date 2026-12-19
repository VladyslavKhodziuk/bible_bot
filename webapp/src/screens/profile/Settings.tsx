import type { MeOut } from '../../api/me'
import { useTimezones, useUpdateNotifications, useUpdateSettings } from '../../api/profile'
import { useT } from '../../i18n/useT'
import { askWriteAccess } from '../../app/writeAccess'
import { TranslationPicker } from '../bible/TranslationPicker'
import { TimezoneOffer } from './TimezoneOffer'

const LANGS = [
  ['uk', 'Українська'],
  ['ru', 'Русский'],
  ['en', 'English'],
  ['es', 'Español'],
] as const
const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/

export function Settings({ me }: { me: MeOut }) {
  const t = useT()
  const update = useUpdateSettings()
  const notif = useUpdateNotifications()
  const tzs = useTimezones().data
  const failed = update.isError || notif.isError
  const rows = [
    { key: 'verse', label: t('app.profile.notif_verse'), on: me.notifications_enabled, time: me.notification_time },
    { key: 'prayer', label: t('app.profile.notif_prayer'), on: me.prayer_notifications_enabled, time: me.prayer_notification_time },
  ] as const
  return (
    <>
      <h2>{t('app.profile.settings_title')}</h2>
      <TimezoneOffer me={me} />
      <label className="profile__field">
        {t('app.profile.language')}
        <select className="profile__select tap" aria-label={t('app.profile.language')} value={me.lang} onChange={(e) => update.mutate({ lang: e.target.value as MeOut['lang'] })}>
          {LANGS.map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
        <small>{t('app.profile.language_hint')}</small>
      </label>
      <div className="profile__field">
        {t('app.profile.translation')}
        <TranslationPicker value={me.translation} />
      </div>
      <label className="profile__field">
        {t('app.profile.timezone')}
        <select className="profile__select tap" value={me.timezone} onChange={(e) => update.mutate({ timezone: e.target.value })}>
          {(tzs?.items ?? [{ name: me.timezone, label: me.timezone }]).map((z) => (
            <option key={z.name} value={z.name}>
              {z.label}
            </option>
          ))}
        </select>
      </label>
      <h2>{t('app.profile.notif_title')}</h2>
      {rows.map((r) => (
        <div className="profile__field profile__field--row" key={r.key}>
          <label>
            <input
              type="checkbox"
              checked={r.on}
              disabled={notif.isPending}
              onChange={(e) => {
                if (e.target.checked) void askWriteAccess()
                notif.mutate({ [r.key]: { enabled: e.target.checked } })
              }}
            />{' '}
            {r.label}
          </label>
          <input
            type="time"
            className="profile__time"
            aria-label={`${r.label}: ${t('app.profile.notif_time')}`}
            value={r.time}
            disabled={!r.on}
            onChange={(e) => TIME_RE.test(e.target.value) && notif.mutate({ [r.key]: { time: e.target.value } })}
          />
        </div>
      ))}
      <p className="profile__muted">{t('app.profile.notif_plans_hint')}</p>
      {failed && <p role="alert">{t('app.error.generic')}</p>}
    </>
  )
}
