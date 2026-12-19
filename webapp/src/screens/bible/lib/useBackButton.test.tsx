import { render } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { useBackButton } from './useBackButton'

const bb = vi.hoisted(() => ({ handler: null as null | (() => void), hide: vi.fn() }))
vi.mock('@telegram-apps/sdk-react', () => ({
  backButton: {
    mount: vi.fn(),
    show: vi.fn(),
    hide: bb.hide,
    onClick: (fn: () => void) => {
      bb.handler = fn
      return vi.fn()
    },
  },
}))

const Screen = () => {
  useBackButton('/bible')
  return <p>{useLocation().pathname}</p>
}

test('BackButton click goes to the target, hide on unmount', async () => {
  const { findByText, unmount } = render(
    <MemoryRouter initialEntries={['/x']}>
      <Routes>
        <Route path="*" element={<Screen />} />
      </Routes>
    </MemoryRouter>,
  )
  await findByText('/x')
  bb.handler?.()
  await findByText('/bible')
  unmount()
  expect(bb.hide).toHaveBeenCalled()
})
