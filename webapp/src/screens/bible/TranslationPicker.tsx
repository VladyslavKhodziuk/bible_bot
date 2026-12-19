import { useTranslations } from '../../api/bible'
import { useUpdateTranslation } from '../../api/me'
import { useT } from '../../i18n/useT'

export function TranslationPicker({ value }: { value: string }) {
  const t = useT()
  const items = useTranslations().data?.items ?? []
  const update = useUpdateTranslation()
  return (
    <select
      className="reader__select tap"
      aria-label={t('app.bible.translation')}
      value={value}
      onChange={(e) => update.mutate(e.target.value)}
    >
      {items.map((tr) => (
        <option key={tr.code} value={tr.code}>
          {t(tr.name_key)}
        </option>
      ))}
    </select>
  )
}
