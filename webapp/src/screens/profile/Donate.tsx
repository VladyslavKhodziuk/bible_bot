import { openInvoice, openLink } from '@telegram-apps/sdk-react'
import { useState } from 'react'
import { createStarsInvoice, useDonateOptions, type DonateMethodOut } from '../../api/profile'
import { useT } from '../../i18n/useT'
import { useBackButton } from '../bible/lib/useBackButton'
import { Loading } from '../bible/Loading'
import { ScreenError } from '../bible/ScreenError'
import { buzz } from '../prayers/lib'

function openExternal(url: string): void {
  try {
    openLink(url)
  } catch {
    window.open(url, '_blank', 'noopener')
  }
}

export function Donate() {
  const t = useT()
  useBackButton('/profile')
  const q = useDonateOptions()
  const [amount, setAmount] = useState('')
  const [msg, setMsg] = useState<{ text: string; error: boolean } | null>(null)
  const [busy, setBusy] = useState(false)
  if (q.isError)
    return <ScreenError message={t('app.error.generic')} retryLabel={t('app.error.retry')} onRetry={() => void q.refetch()} />
  if (!q.data) return <Loading />
  const { min_stars: min, max_stars: max } = q.data
  const n = Number(amount)
  const valid = Number.isInteger(n) && n >= min && n <= max

  async function pay(stars: number) {
    setBusy(true)
    setMsg(null)
    try {
      const { url } = await createStarsInvoice(stars)
      const status = await openInvoice(url, 'url')
      if (status === 'paid') {
        buzz()
        setMsg({ text: t('app.profile.donate_thanks'), error: false })
      } else if (status === 'cancelled') setMsg({ text: t('app.profile.donate_cancelled'), error: false })
      else if (status === 'failed') setMsg({ text: t('app.profile.donate_failed'), error: true })
    } catch {
      setMsg({ text: t('app.profile.donate_failed'), error: true })
    } finally {
      setBusy(false)
    }
  }

  const copy = (phone: string) =>
    void navigator.clipboard
      ?.writeText(phone)
      .then(() => setMsg({ text: t('app.profile.donate_copied'), error: false }))
      .catch(() => undefined) // the number stays visible on the button

  const method = (m: DonateMethodOut) =>
    m.url ? (
      <button key={m.kind} className="profile__row tap" onClick={() => openExternal(m.url!)}>
        {t(`app.profile.method_${m.kind}`)}
      </button>
    ) : m.phone ? (
      <button key={m.kind} className="profile__row tap" onClick={() => copy(m.phone!)}>
        {t('app.profile.donate_copy_bizum')}: {m.phone}
      </button>
    ) : null

  return (
    <section className="screen profile">
      <h1>{t('app.profile.donate_title')}</h1>
      <p>{t('app.profile.donate_text')}</p>
      <div className="profile__presets">
        {q.data.presets.map((p) => (
          <button key={p.stars} className="profile__btn tap" disabled={busy} onClick={() => void pay(p.stars)}>
            {p.stars} ⭐
          </button>
        ))}
      </div>
      <label className="profile__field">
        {t('app.profile.donate_custom')}
        <input
          type="number"
          inputMode="numeric"
          min={min}
          max={max}
          value={amount}
          placeholder={t('app.profile.donate_range', { min, max })}
          onChange={(e) => setAmount(e.target.value)}
        />
      </label>
      <button className="profile__btn tap" disabled={!valid || busy} onClick={() => void pay(n)}>
        {t('app.profile.donate_pay', { amount: valid ? n : '' })}
      </button>
      {msg && <p role={msg.error ? 'alert' : 'status'}>{msg.text}</p>}
      {q.data.methods.length > 0 && <h2>{t('app.profile.donate_other')}</h2>}
      <div className="profile__list">{q.data.methods.map(method)}</div>
    </section>
  )
}
