import { http, HttpResponse } from 'msw'
import { server } from '../test/server'
import { mockTelegram, TEST_INIT_DATA } from '../test/telegramMock'
import { apiFetch, ApiError } from './client'

describe('apiFetch', () => {
  test('apiFetch sends tma header', async () => {
    mockTelegram()
    let auth: string | null = null
    server.use(
      http.get('/api/ping', ({ request }) => {
        auth = request.headers.get('Authorization')
        return HttpResponse.json({ ok: true })
      }),
    )
    await expect(apiFetch('/api/ping')).resolves.toEqual({ ok: true })
    expect(auth).toBe(`tma ${TEST_INIT_DATA}`)
  })

  test('apiFetch throws ApiError with server code', async () => {
    server.use(
      http.post('/api/plans', () =>
        HttpResponse.json({ error: 'limit_exceeded', detail: 3 }, { status: 409 }),
      ),
    )
    const err = await apiFetch('/api/plans', { method: 'POST' }).catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 409, code: 'limit_exceeded' })
  })
})
