export type Tokens = { access: string; refresh: string }
export type Account = { id: number; email: string; first_name: string; last_name: string; is_staff: boolean }
export type Credentials = { email: string; password: string }
export type Registration = Credentials & { first_name: string; last_name: string; confirm_password: string }
export type AccountTokens = Tokens & { account?: Account }
export type RegistrationResult = Omit<Account, 'is_staff'> | {
  verification_required: true; challenge: string; email: string
}
export type EventMetadata = {
  event_code: string; name: string; venue: string; category: string;
  starts_at: string; ticket_price: string
}
export type EventInput = EventMetadata & { seats_available: number }
export type Event = EventInput & { id: number }
export type Booking = {
  id: number; event: number; tickets: number; total_price: string;
  booked_at: string; status: 'confirmed' | 'cancelled'
}
export type BookingHistory = Booking & { event_name: string; event_starts_at: string }
export type Filters = Partial<Record<'name' | 'venue' | 'category' | 'date_from' | 'date_to' | 'min_price' | 'max_price', string>>
type TokenStorage = { get: () => Tokens | null; set: (tokens: Tokens | null) => void }

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function errorText(value: unknown): string {
  if (typeof value === 'string') return value
  if (Array.isArray(value)) return value.map(errorText).filter(Boolean).join(' ')
  if (value && typeof value === 'object') return Object.values(value).map(errorText).filter(Boolean).join(' ')
  return ''
}

export function eventSearchPath(filters: Filters) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    const clean = value?.trim()
    if (clean) query.set(key, clean)
  }
  return query.size ? `/api/events/search?${query}` : '/api/events'
}

export function createApiClient(base: string, storage: TokenStorage, fetcher = globalThis.fetch) {
  let refreshing: { token: string; task: Promise<Tokens> } | undefined
  const cachedEvents = new Map<string, { expires: number; task: Promise<Event[]> }>()
  const sessionExpired = () => new ApiError(401, 'Your session expired. Sign in to continue.')
  const root = base.replace(/\/+$/, '')

  async function send<T>(path: string, method: string, data?: unknown, access?: string): Promise<T> {
    const headers = new Headers({ Accept: 'application/json' })
    if (data !== undefined) headers.set('Content-Type', 'application/json')
    if (access) headers.set('Authorization', `Bearer ${access}`)
    let response: Response
    try {
      response = await fetcher(root + path, {
        method, headers, body: data === undefined ? undefined : JSON.stringify(data),
        signal: AbortSignal.timeout(75_000),
      })
    } catch (error) {
      if (error instanceof DOMException && error.name === 'TimeoutError') {
        throw new ApiError(0, 'Afterhours took too long to respond. Try again in a moment.')
      }
      throw new ApiError(0, 'Could not reach Afterhours. Check your connection and try again.')
    }
    const body: unknown = response.status === 204 ? undefined : await response.json().catch(() => undefined)
    if (!response.ok) {
      const detail = body && typeof body === 'object' && 'detail' in body ? errorText(body.detail) : errorText(body)
      throw new ApiError(response.status, detail || `The request failed (${response.status}).`)
    }
    return body as T
  }

  function refresh(token: string) {
    if (refreshing?.token === token) return refreshing.task
    const task = send<{ access: string; refresh?: string }>('/api/auth/refresh', 'POST', { refresh: token })
      .then((result) => {
        if (storage.get()?.refresh !== token) throw sessionExpired()
        const updated = { access: result.access, refresh: result.refresh || token }
        storage.set(updated)
        return updated
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && [400, 401, 403].includes(error.status)) {
          if (storage.get()?.refresh === token) storage.set(null)
          throw sessionExpired()
        }
        throw error
      })
      .finally(() => { if (refreshing?.task === task) refreshing = undefined })
    refreshing = { token, task }
    return task
  }

  async function authorized<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
    const original = storage.get()
    if (!original) throw sessionExpired()
    try {
      return await send<T>(path, method, data, original.access)
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error
      const current = storage.get()
      if (!current || current.refresh !== original.refresh) throw sessionExpired()
      const updated = current.access !== original.access ? current : await refresh(original.refresh)
      try {
        return await send<T>(path, method, data, updated.access)
      } catch (retryError) {
        if (retryError instanceof ApiError && retryError.status === 401) {
          if (storage.get() === updated) storage.set(null)
          throw sessionExpired()
        }
        throw retryError
      }
    }
  }

  async function mutate<T>(path: string, method: string, data?: unknown): Promise<T> {
    const result = await authorized<T>(path, method, data)
    cachedEvents.clear()
    return result
  }

  let warmed = false
  return {
    warmAuth() {
      if (!root || warmed) return
      warmed = true
      void send('/healthz', 'GET').catch(() => { warmed = false })
    },
    register: (form: Registration) => send<RegistrationResult>('/api/auth/register', 'POST', form),
    login: (form: Credentials) => send<AccountTokens>('/api/auth/login?include=account', 'POST', form),
    verifyEmail: (challenge: string, code: string) =>
      send<AccountTokens>('/api/auth/verify-email', 'POST', { challenge, code }),
    resendEmail: (challenge: string) => send<void>('/api/auth/resend-email-code', 'POST', { challenge }),
    forgotPassword: (email: string) => send<{ challenge: string }>('/api/auth/forgot-password', 'POST', { email }),
    verifyResetCode: (challenge: string, code: string) =>
      send<{ reset_token: string }>('/api/auth/verify-reset-code', 'POST', { challenge, code }),
    resetPassword: (challenge: string, reset_token: string, password: string, confirm_password: string) =>
      send<void>('/api/auth/reset-password', 'POST', { challenge, reset_token, password, confirm_password }),
    profile: () => authorized<Account>('/api/auth/me'),
    clearCache: () => cachedEvents.clear(),
    events(filters: Filters = {}, fresh = false) {
      const path = eventSearchPath(filters)
      const previous = cachedEvents.get(path)
      if (!fresh && previous && previous.expires > Date.now()) return previous.task
      if (cachedEvents.size >= 24) cachedEvents.clear()
      const task = authorized<Event[]>(path).catch((error: unknown) => {
        if (cachedEvents.get(path)?.task === task) cachedEvents.delete(path)
        throw error
      })
      cachedEvents.set(path, { expires: Date.now() + 15_000, task })
      return task
    },
    event: (id: number) => authorized<Event>(`/api/events/${id}`),
    managedEvents: () => authorized<Event[]>('/api/events/manage'),
    createEvent: (form: EventInput) => mutate<Event>('/api/events', 'POST', form),
    updateEvent: (id: number, form: EventMetadata) => mutate<Event>(`/api/events/${id}`, 'PATCH', form),
    deleteEvent: (id: number) => mutate<void>(`/api/events/${id}`, 'DELETE'),
    addSeats: (id: number, seats: number) => mutate<Event>(`/api/events/${id}/add-seats`, 'POST', { seats }),
    book: (id: number, tickets: number) => mutate<Booking>(`/api/events/${id}/book`, 'POST', { tickets }),
    bookings: () => authorized<BookingHistory[]>('/api/bookings/me'),
    cancel: (id: number) => mutate<Booking>(`/api/bookings/${id}/cancel`, 'POST'),
  }
}
