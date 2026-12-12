import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowRight } from 'lucide-react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { ApiError } from './api'
import { messageOf, useSession } from './session'
import { Feedback } from './ui'

export default function AuthPage({ register = false }: { register?: boolean }) {
  const { api, account, signIn, startSession } = useSession()
  const location = useLocation()
  const [busy, setBusy] = useState(false)
  const [created, setCreated] = useState(false)
  const [pending, setPending] = useState<{ challenge: string; email: string } | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [slow, setSlow] = useState(false)
  const from = typeof location.state?.from === 'string' ? location.state.from : '/'
  useEffect(() => { api.warmAuth() }, [api])
  useEffect(() => {
    if (!busy) return
    const timer = window.setTimeout(() => setSlow(true), 6000)
    return () => window.clearTimeout(timer)
  }, [busy])
  if (account) return <Navigate to={from} replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const email = String(form.get('email')).trim()
    const password = String(form.get('password'))
    const confirmation = String(form.get('confirm_password'))
    if (register && !created && !pending && password !== confirmation) {
      setError('The passwords don’t match.')
      return
    }
    setSlow(false)
    setBusy(true)
    setError('')
    try {
      if (pending) {
        await startSession(await api.verifyEmail(pending.challenge, String(form.get('code'))))
        return
      }
      if (register && !created) {
        const result = await api.register({
          email, password, confirm_password: confirmation,
          first_name: String(form.get('first_name')), last_name: String(form.get('last_name')),
        })
        if ('verification_required' in result) {
          setPending(result)
          return
        }
        setCreated(true)
      }
      await signIn({ email, password })
    } catch (failure) {
      setError(!register && failure instanceof ApiError && failure.status === 401
        ? 'Email or password is incorrect.' : messageOf(failure))
    } finally {
      setBusy(false)
    }
  }

  async function resend() {
    if (!pending || busy) return
    setBusy(true)
    setSlow(false)
    setError('')
    setNotice('')
    try {
      await api.resendEmail(pending.challenge)
      setNotice('A new code was sent. Use the most recent email.')
    } catch (failure) {
      setError(messageOf(failure))
    } finally {
      setBusy(false)
    }
  }

  return <section className="auth-layout content-width">
    <div className="auth-art" aria-hidden="true"><img src="/art/blue-room.webp" alt="" width="720" height="504" /></div>
    <div className="auth-form">
      <h1>{pending ? 'Verify your email' : register ? 'Create an account' : 'Sign in'}</h1>
      <p>{pending ? `Enter the six-digit code sent to ${pending.email}.` : register ? 'Book tickets and find them again in My bookings.' : 'Access upcoming events and your bookings.'}</p>
      <form onSubmit={submit} className="field-stack">
        <fieldset disabled={busy} className="field-stack">
          {!pending && register && <div className="field-pair">
            <label>First name<input name="first_name" autoComplete="given-name" maxLength={150} /></label>
            <label>Last name<input name="last_name" autoComplete="family-name" maxLength={150} /></label>
          </div>}
          {pending
            ? <label>Verification code<input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required /></label>
            : <>
              <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
              <label>Password<input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'}
                minLength={register ? 8 : undefined} required /></label>
              {register && !created && <label>Confirm password<input name="confirm_password" type="password"
                autoComplete="new-password" minLength={8} required /></label>}
            </>}
          {!register && <Link className="text-link" to="/forgot-password">Forgot password?</Link>}
          {created && <Feedback>Account created. You can retry signing in below.</Feedback>}
          {busy && slow && <Feedback>The server is taking longer than usual. Your request is still in progress.</Feedback>}
          <Feedback>{notice}</Feedback>
          <Feedback error>{error}</Feedback>
          <button className="button button-accent" type="submit">{busy ? 'Please wait…' : pending ? 'Verify email' : register && !created ? 'Create account' : 'Sign in'} <ArrowRight size={19} aria-hidden="true" /></button>
          {pending && <button className="text-link justify-self-start" type="button" onClick={() => void resend()}>Send a new code</button>}
        </fieldset>
      </form>
      <p>{register ? 'Already have an account? ' : 'New to Afterhours? '}
        <Link className="text-link" to={register ? '/login' : '/register'} state={{ from }}>{register ? 'Sign in' : 'Create an account'}</Link>
      </p>
    </div>
  </section>
}
