import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, createApiClient } from './api'
import type { Account, AccountTokens, Credentials, Tokens } from './api'

type Session = {
  api: ReturnType<typeof createApiClient>
  account: Account | null
  checking: boolean
  expired: boolean
  sessionError: string
  signIn: (data: Credentials) => Promise<void>
  startSession: (data: AccountTokens) => Promise<void>
  signOut: () => void
  retrySession: () => void
}

const key = 'afterhours.session'
const SessionContext = createContext<Session | null>(null)

function storedTokens(): Tokens | null {
  try {
    const data = JSON.parse(sessionStorage.getItem(key) || 'null')
    return data && typeof data.access === 'string' && typeof data.refresh === 'string' ? data : null
  } catch {
    return null
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [initialTokens] = useState(storedTokens)
  const [account, setAccount] = useState<Account | null>(null)
  const [checking, setChecking] = useState(Boolean(initialTokens))
  const [expired, setExpired] = useState(false)
  const [sessionError, setSessionError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [{ api, storage }] = useState(() => {
    let tokens = initialTokens
    const storage = {
      get: () => tokens,
      set(next: Tokens | null) {
        if (!next && tokens) {
          setExpired(true)
          setAccount(null)
        }
        tokens = next
        try {
          if (next) sessionStorage.setItem(key, JSON.stringify(next))
          else sessionStorage.removeItem(key)
        } catch {
          // Keep the in-memory session usable when browser storage is unavailable.
        }
      },
    }
    return { api: createApiClient(import.meta.env.VITE_API_BASE_URL || '', storage), storage }
  })

  useEffect(() => {
    if (!storage.get()) return
    let live = true
    api.profile().then((profile) => {
      if (live) setAccount(profile)
    }).catch((error: unknown) => {
      if (live && !(error instanceof ApiError && error.status === 401)) {
        setSessionError(messageOf(error))
      }
    }).finally(() => {
      if (live) setChecking(false)
    })
    return () => { live = false }
  }, [api, storage, attempt])

  async function signIn(data: Credentials) {
    await startSession(await api.login(data))
  }

  async function startSession({ access, refresh, account: profile }: AccountTokens) {
    api.clearCache()
    storage.set({ access, refresh })
    try {
      setAccount(profile ?? await api.profile())
      setSessionError('')
      setExpired(false)
    } catch (error) {
      storage.set(null)
      setExpired(false)
      throw error
    }
  }

  const signOut = useCallback(() => {
    storage.set(null)
    api.clearCache()
    setAccount(null)
    setExpired(false)
    setSessionError('')
    setChecking(false)
  }, [api, storage])

  function retrySession() {
    setSessionError('')
    setChecking(true)
    setAttempt((value) => value + 1)
  }

  return <SessionContext.Provider value={{ api, account, checking, expired, sessionError, signIn, startSession, signOut, retrySession }}>
    {children}
  </SessionContext.Provider>
}

export function useSession() {
  const session = useContext(SessionContext)
  if (!session) throw new Error('SessionProvider is required.')
  return session
}

export function messageOf(error: unknown) {
  return error instanceof Error ? error.message : 'Something went wrong. Try again.'
}
