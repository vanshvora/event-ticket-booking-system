import assert from 'node:assert/strict'
import { test } from 'node:test'
import { ApiError, createApiClient, eventSearchPath } from '../src/api.ts'

test('builds the backend search path with encoded, non-empty filters', () => {
  assert.equal(eventSearchPath({}), '/api/events')
  assert.equal(
    eventSearchPath({ name: ' Jazz & soul ', venue: '', min_price: '0', date_to: '2027-01-15' }),
    '/api/events/search?name=Jazz+%26+soul&min_price=0&date_to=2027-01-15',
  )
})

test('concurrent rejected requests share one JWT refresh and retry with its access token', async () => {
  let tokens = { access: 'expired', refresh: 'refresh-token' }
  let refreshes = 0
  const client = createApiClient('', {
    get: () => tokens,
    set: (next) => { if (next) tokens = next },
  }, async (input, init) => {
    const auth = new Headers(init?.headers).get('Authorization')
    if (String(input) === '/api/auth/refresh') {
      refreshes += 1
      return Response.json({ access: 'renewed' })
    }
    if (auth === 'Bearer renewed') return Response.json({ ok: true })
    return Response.json({ detail: 'Expired' }, { status: 401 })
  })

  assert.deepEqual(await Promise.all([client.profile(), client.bookings()]), [{ ok: true }, { ok: true }])
  assert.equal(refreshes, 1)
  assert.deepEqual(tokens, { access: 'renewed', refresh: 'refresh-token' })
})

test('an expired refresh token clears the session and reports a useful message', async () => {
  let tokens: { access: string; refresh: string } | null = { access: 'old', refresh: 'bad' }
  const client = createApiClient('', {
    get: () => tokens,
    set: (next) => { tokens = next },
  }, async () => Response.json({ detail: 'Invalid token' }, { status: 401 }))

  await assert.rejects(client.profile(), { message: 'Your session expired. Sign in to continue.' })
  assert.equal(tokens, null)
})

test('booking preserves the server availability error and sends a JSON integer', async () => {
  const client = createApiClient('https://tickets.example', {
    get: () => ({ access: 'access', refresh: 'refresh' }),
    set: () => {},
  }, async (input, init) => {
    assert.equal(input, 'https://tickets.example/api/events/7/book')
    assert.equal(init?.body, '{"tickets":2}')
    return Response.json({ tickets: ['There are not enough seats available.'] }, { status: 400 })
  })

  await assert.rejects(
    client.book(7, 2),
    (error: unknown) => error instanceof ApiError && error.status === 400 &&
      error.message === 'There are not enough seats available.',
  )
})
