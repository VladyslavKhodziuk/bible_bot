import { beforeEach, describe, expect, it, vi } from 'vitest'

const sdk = vi.hoisted(() => ({
  allows: undefined as boolean | undefined,
  available: true,
  request: vi.fn(),
}))

vi.mock('@telegram-apps/sdk-react', () => ({
  retrieveLaunchParams: () => ({ tgWebAppData: { user: { allows_write_to_pm: sdk.allows } } }),
  requestWriteAccess: Object.assign(sdk.request, { isAvailable: () => sdk.available }),
}))

import { askWriteAccess, askWriteAccessOnce } from './writeAccess'

beforeEach(() => {
  sdk.allows = undefined
  sdk.available = true
  sdk.request.mockReset().mockResolvedValue('allowed')
  localStorage.clear()
})

describe('askWriteAccess', () => {
  it('asks when the bot may not write to the user', async () => {
    await askWriteAccess()
    expect(sdk.request).toHaveBeenCalledOnce()
  })

  it('does not ask when the bot already may write', async () => {
    sdk.allows = true
    await askWriteAccess()
    expect(sdk.request).not.toHaveBeenCalled()
  })

  it('does nothing outside Telegram or on old clients', async () => {
    sdk.available = false
    await askWriteAccess()
    expect(sdk.request).not.toHaveBeenCalled()
  })

  it('swallows a refusal or an error', async () => {
    sdk.request.mockRejectedValue(new Error('denied'))
    await expect(askWriteAccess()).resolves.toBeUndefined()
  })
})

describe('askWriteAccessOnce', () => {
  it('asks only on the first launch', async () => {
    await askWriteAccessOnce()
    await askWriteAccessOnce()
    expect(sdk.request).toHaveBeenCalledOnce()
  })
})
