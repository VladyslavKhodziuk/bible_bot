import { pluralKey } from './plural'

test('ru/uk plural categories', () => {
  for (const lang of ['ru', 'uk']) {
    expect([1, 2, 5, 11, 21, 22, 25].map((n) => pluralKey(lang, n))).toEqual([
      'one', 'few', 'many', 'many', 'one', 'few', 'many',
    ])
  }
})

test('en/es plural categories', () => {
  for (const lang of ['en', 'es']) expect([1, 2].map((n) => pluralKey(lang, n))).toEqual(['one', 'other'])
})
