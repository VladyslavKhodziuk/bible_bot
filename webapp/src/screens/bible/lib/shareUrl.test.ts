import { shareUrl } from './shareUrl'

test('spaces become %20 and a literal + survives as %2B', () => {
  expect(shareUrl('a b+c', 'https://t.me/bot')).toBe('https://t.me/share/url?url=https%3A%2F%2Ft.me%2Fbot&text=a%20b%2Bc')
})
