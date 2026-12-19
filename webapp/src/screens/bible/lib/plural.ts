export function pluralKey(lang: string, n: number): 'one' | 'few' | 'many' | 'other' {
  return new Intl.PluralRules(lang).select(n) as 'one' | 'few' | 'many' | 'other'
}
