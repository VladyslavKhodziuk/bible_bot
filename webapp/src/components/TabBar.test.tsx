import { render, screen, waitFor } from '@testing-library/react'
import { TestProviders } from '../test/TestProviders'
import { TabBar } from './TabBar'

test('TabBar renders 6 tabs from i18n and marks active', async () => {
  render(<TabBar />, { wrapper: (p) => <TestProviders {...p} route="/plans" /> })
  await screen.findByRole('link', { name: 'Плани' })
  const links = screen.getAllByRole('link')
  await waitFor(() =>
    expect(links.map((l) => l.textContent)).toEqual([
      'Головна',
      'Біблія',
      'Плани',
      'Молитви',
      'Пастир',
      'Профіль',
    ]),
  )
  expect(screen.getByRole('link', { name: 'Плани' })).toHaveAttribute('aria-current', 'page')
  expect(screen.getByRole('link', { name: 'Головна' })).not.toHaveAttribute('aria-current')
})
