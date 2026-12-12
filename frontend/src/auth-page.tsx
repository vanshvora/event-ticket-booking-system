import { useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowRight } from 'lucide-react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { messageOf, useSession } from './session'
import { Feedback } from './ui'

export default function AuthPage({ register = false }: { register?: boolean }) {
  const { api, account, signIn } = useSession()
  const location = useLocation()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [created, setCreated] = useState(false)
  const [error, setError] = useState('')
  const from = typeof location.state?.from === 'string' ? location.state.from : '/'
  if (account) return <Navigate to={from} replace />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const email = String(form.get('email')).trim()
    const password = String(form.get('password'))
    setBusy(true)
    setError('')
    try {
      if (register && !created) {
        await api.register({ email, password, first_name: String(form.get('first_name')), last_name: String(form.get('last_name')) })
        setCreated(true)
      }
      await signIn({ email, password })
      navigate(from, { replace: true })
    } catch (failure) {
      setError(messageOf(failure))
    } finally {
      setBusy(false)
    }
  }

  return <section className="auth-layout content-width">
    <div className="auth-art" aria-hidden="true"><img src="/art/blue-room.webp" alt="" width="720" height="504" /></div>
    <div className="auth-form">
      <h1>{register ? 'Create an account' : 'Sign in'}</h1>
      <p>{register ? 'Book tickets and find them again in My bookings.' : 'Access upcoming events and your bookings.'}</p>
      <form onSubmit={submit} className="field-stack">
        <fieldset disabled={busy} className="field-stack">
          {register && <div className="field-pair">
            <label>First name<input name="first_name" autoComplete="given-name" maxLength={150} /></label>
            <label>Last name<input name="last_name" autoComplete="family-name" maxLength={150} /></label>
          </div>}
          <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
          <label>Password<input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'}
            minLength={register ? 8 : undefined} required /></label>
          {created && <Feedback>Account created. You can retry signing in below.</Feedback>}
          <Feedback error>{error}</Feedback>
          <button className="button button-accent" type="submit">{busy ? 'Please wait…' : register && !created ? 'Create account' : 'Sign in'} <ArrowRight size={19} aria-hidden="true" /></button>
        </fieldset>
      </form>
      <p>{register ? 'Already have an account? ' : 'New to Afterhours? '}
        <Link className="text-link" to={register ? '/login' : '/register'} state={{ from }}>{register ? 'Sign in' : 'Create an account'}</Link>
      </p>
    </div>
  </section>
}
