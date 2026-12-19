export const FONT_STEPS = [15, 17, 19, 22]
const KEY = 'bible.fontStep'
const DEFAULT_STEP = 1

export function loadFontStep(): number {
  const n = Number(localStorage.getItem(KEY))
  return Number.isInteger(n) && n >= 0 && n < FONT_STEPS.length && localStorage.getItem(KEY) !== null ? n : DEFAULT_STEP
}

export function saveFontStep(step: number): void {
  localStorage.setItem(KEY, String(step))
}
