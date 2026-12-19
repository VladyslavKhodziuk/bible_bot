import { useT } from '../../i18n/useT'
import './sheet.css'

export const NOTE_MAX = 500

export function NoteInput({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const t = useT()
  return (
    <div className="note">
      <textarea
        className="note__box"
        rows={3}
        value={value}
        placeholder={t('app.bible.note_placeholder')}
        onChange={(e) => onChange(e.target.value)}
      />
      <span className={value.length > NOTE_MAX ? 'note__n note__n--over' : 'note__n'}>
        {value.length}/{NOTE_MAX}
      </span>
    </div>
  )
}
