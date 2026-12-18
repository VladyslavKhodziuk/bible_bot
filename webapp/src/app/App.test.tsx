import { render, screen } from '@testing-library/react'
import { vi } from 'vitest'
import { TestProviders } from '../test/TestProviders'
import { App } from './App'

test('App shows greeting with first_name from /api/me', async () => {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-12-18T12:00:00Z') }) // 13:00 Kyiv -> day
  render(<App />, { wrapper: TestProviders })
  expect(await screen.findByRole('heading', { name: 'Добрий день, Олексій' })).toBeInTheDocument()
  vi.useRealTimers()
})
