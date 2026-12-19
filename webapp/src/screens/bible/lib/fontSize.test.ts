import { FONT_STEPS, loadFontStep, saveFontStep } from './fontSize'

beforeEach(() => localStorage.clear())

test('default step is index 1', () => {
  expect(FONT_STEPS).toEqual([15, 17, 19, 22])
  expect(loadFontStep()).toBe(1)
})

test('saves and ignores garbage', () => {
  saveFontStep(3)
  expect(loadFontStep()).toBe(3)
  localStorage.setItem('bible.fontStep', '99')
  expect(loadFontStep()).toBe(1)
})
