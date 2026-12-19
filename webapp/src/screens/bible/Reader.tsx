import { memo, useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, useParams, useSearchParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { prefetchChapter, useBooks, useChapter, useMarkRead, useExplainCounter, type ReadOut } from '../../api/bible'
import { useMe, type MeOut } from '../../api/me'
import { useT } from '../../i18n/useT'
import { CounterCard } from './CounterCard'
import { FONT_STEPS, loadFontStep, saveFontStep } from './lib/fontSize'
import { useBackButton } from './lib/useBackButton'
import { useLongPress } from './lib/useLongPress'
import { ReaderBar } from './ReaderBar'
import { ScreenError } from './ScreenError'
import { TranslationPicker } from './TranslationPicker'
import { VerseSheet } from './VerseSheet'
import './reader.css'

type VersesProps = { verses: string[]; hit: number; marks: Record<string, number>; sel: number }

const Verses = memo(function Verses({ verses, hit, marks, sel }: VersesProps) {
  return verses.map((text, i) => {
    const v = i + 1
    const cls = ['reader__verse', v === hit && 'reader__verse--hit', v === sel && 'reader__verse--sel']
    return (
      <p key={v} id={`v-${v}`} data-v={v} className={cls.filter(Boolean).join(' ')}>
        <span className="reader__num">{marks[String(v)] ? '🔖' : v}</span>
        <span>{text}</span>
      </p>
    )
  })
})

export function Reader() {
  const t = useT()
  const me = useMe()
  if (me.isError) return <ScreenError message={t('app.error.generic')} onRetry={() => void me.refetch()} />
  if (!me.data) return null
  return <Loaded me={me.data} />
}

function Loaded({ me }: { me: MeOut }) {
  const t = useT()
  const qc = useQueryClient()
  const { abbrev = '', chapter } = useParams()
  const n = Number(chapter)
  const hit = Number(useSearchParams()[0].get('v')) || 0
  const tr = me.translation
  const books = useBooks(tr)
  const chap = useChapter(tr, abbrev, n)
  const { mutateAsync: markRead } = useMarkRead()
  const explain = useExplainCounter()
  const [step, setStep] = useState(loadFontStep)
  const [card, setCard] = useState<(ReadOut & { kind: NonNullable<ReadOut['kind']> }) | null>(null)
  const lastRead = useRef('')
  const shown = useRef(new Set<string>()) // parallel POSTs may both return a card: show each once
  const [sel, setSel] = useState(0)
  const press = useLongPress(setSel)
  const closeCard = useCallback(() => setCard(null), [])
  useBackButton(`/bible/book/${abbrev}`)

  const loaded = chap.isSuccess
  useEffect(() => {
    const key = `${tr}/${abbrev}/${n}`
    if (!loaded || lastRead.current === key) return // StrictMode runs effects twice
    lastRead.current = key
    markRead({ translation: tr, abbrev, chapter: n })
      .then((res) => {
        const id = res.kind === 'milestone' ? `m${res.milestone}` : res.kind
        if (!res.kind || !id || shown.current.has(id)) return
        shown.current.add(id)
        setCard({ ...res, kind: res.kind })
      })
      .catch(() => {}) // a failed mark must not stop reading
  }, [loaded, tr, abbrev, n, markRead])

  const next = chap.data?.next
  useEffect(() => {
    if (next) void prefetchChapter(qc, tr, next.abbrev, next.chapter)
  }, [qc, tr, next])

  useEffect(() => {
    if (!loaded) return
    document.getElementById(hit ? `v-${hit}` : 'reader-top')?.scrollIntoView({ block: hit ? 'center' : 'start' })
  }, [loaded, hit, abbrev, n])

  if (books.isError || chap.isError)
    return <ScreenError message={t('app.error.generic')} onRetry={() => void Promise.all([books.refetch(), chap.refetch()])} />
  if (!books.data) return null
  const book = books.data.find((b) => b.abbrev === abbrev)
  if (!book || !(n >= 1 && n <= book.chapters))
    return <Navigate to="/bible" replace state={{ notice: 'translation_missing_book' }} />
  if (!chap.data) return null

  return (
    <section className="screen reader">
      <div className="reader__head">
        <TranslationPicker value={tr} />
        <button
          className="reader__aa tap"
          aria-label={t('app.bible.font_size')}
          onClick={() => {
            const s = (step + 1) % FONT_STEPS.length
            saveFontStep(s)
            setStep(s)
          }}
        >
          Aa
        </button>
      </div>
      {card && (
        <CounterCard
          card={card}
          onClose={() => {
            closeCard()
            if (card.kind === 'onboarding') explain.mutate()
          }}
        />
      )}
      <h1 id="reader-top">
        {chap.data.book_name} {chap.data.chapter}
      </h1>
      <div data-testid="verses" style={{ fontSize: FONT_STEPS[step] }} {...press}>
        <Verses verses={chap.data.verses} hit={hit} marks={chap.data.bookmarks} sel={sel} />
      </div>
      {sel > 0 && <VerseSheet chap={chap.data} verse={sel} onClose={() => setSel(0)} />}
      <ReaderBar chap={chap.data} />
    </section>
  )
}
