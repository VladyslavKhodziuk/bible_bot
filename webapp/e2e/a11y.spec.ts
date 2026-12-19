import { expect, test } from './fixtures'
import { SCREENS } from './screens'

// Stage 7: WCAG 2.1 AA without extra packages — text contrast (1.4.3) and touch targets
// of 44x44 CSS px (2.5.5). Every screen, both themes, two UI languages (es has the longest strings).

type Problem = string

/** Runs in the page: returns one line per element that breaks contrast or size. */
function audit(): Problem[] {
  const parse = (c: string): number[] => (c.match(/[\d.]+/g) ?? []).map(Number)
  const lum = ([r, g, b]: number[]) => {
    const ch = (v: number) => {
      const s = v / 255
      return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
    }
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)
  }
  const blend = (top: number[], under: number[]) => {
    const a = top[3] ?? 1
    return [0, 1, 2].map((i) => top[i] * a + under[i] * (1 - a))
  }
  /** Solid background behind `el`, or null when an image/gradient is under it (not computable). */
  const background = (el: Element | null): number[] | null => {
    const layers: number[][] = []
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e)
      if (cs.backgroundImage !== 'none') return null
      const c = parse(cs.backgroundColor)
      if ((c[3] ?? 1) > 0) layers.push(c)
      if ((c[3] ?? 1) >= 1) break
    }
    let bg = [255, 255, 255]
    for (const layer of layers.reverse()) bg = blend(layer, bg)
    return bg
  }
  const visible = (el: Element) => {
    const r = el.getBoundingClientRect()
    const cs = getComputedStyle(el)
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && Number(cs.opacity) > 0
  }
  const label = (el: Element) =>
    `${el.tagName.toLowerCase()}.${[...el.classList].join('.')} "${(el.textContent ?? '').trim().slice(0, 30)}"`

  const out: Problem[] = []
  for (const el of document.querySelectorAll('body *')) {
    const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent?.trim())
    if (!hasText || !visible(el)) continue
    // WCAG 1.4.3 exempts inactive controls.
    if (el.closest(':disabled, [aria-disabled="true"]')) continue
    const cs = getComputedStyle(el)
    const bg = background(el)
    if (!bg) continue
    // `opacity` on the text or an ancestor fades the text too.
    let opacity = 1
    for (let e: Element | null = el; e; e = e.parentElement)
      opacity *= Number(getComputedStyle(e).opacity)
    const [r, g, b, a = 1] = parse(cs.color)
    const fg = blend([r, g, b, a * opacity], bg)
    const [l1, l2] = [lum(fg), lum(bg)].sort((a, b) => b - a)
    const ratio = (l1 + 0.05) / (l2 + 0.05)
    const size = parseFloat(cs.fontSize)
    const large = size >= 24 || (size >= 18.66 && Number(cs.fontWeight) >= 700)
    if (ratio < (large ? 3 : 4.5)) out.push(`contrast ${ratio.toFixed(2)}: ${label(el)}`)
  }
  const targets = 'button, a[href], [role="button"], [role="tab"], input, select, textarea, summary'
  for (const el of document.querySelectorAll(targets)) {
    if (!visible(el)) continue
    // WCAG 2.5.8 exception: a link inside a sentence.
    if (el.tagName === 'A' && el.parentElement?.closest('p')) continue
    // A checkbox counts with its <label>: the whole label is the tap area.
    const r = (el.closest('label') ?? el).getBoundingClientRect()
    if (r.width < 44 || r.height < 44) {
      out.push(`target ${Math.round(r.width)}x${Math.round(r.height)}: ${label(el)}`)
    }
  }
  return out
}

// Known findings (docs/audit/2026-12-19-stage-7-findings.md): remove a line when its fix lands.
const KNOWN: Record<string, { id: string; theme?: 'light' | 'dark' }> = {
  home: { id: 'A11Y-3' }, // verse reference link is 24 px tall
  prayers: { id: 'A11Y-4', theme: 'dark' }, // prayer card link contrast 1.40:1
  profile: { id: 'A11Y-2' }, // notification checkbox labels are 24 px tall
  'profile-faq': { id: 'A11Y-1' }, // FAQ <summary> rows are 24 px tall
  'profile-history': { id: 'A11Y-5', theme: 'light' }, // .profile__muted: muted color + opacity 0.8 = 3.72:1
}

for (const langCode of ['uk', 'es']) {
  test.describe(`a11y ${langCode}`, () => {
    test.use({ userOffset: langCode === 'uk' ? 700 : 750, langCode })

    for (const screen of SCREENS) {
      test(`${screen.name}: contrast >= 4.5 and targets >= 44px`, async ({
        tgPage: page,
        themeName,
      }) => {
        const known = KNOWN[screen.name]
        test.fail(!!known && (!known.theme || known.theme === themeName), known?.id)
        await page.goto(screen.path)
        await page.waitForLoadState('networkidle')
        expect(await page.evaluate(audit)).toEqual([])
      })
    }
  })
}
