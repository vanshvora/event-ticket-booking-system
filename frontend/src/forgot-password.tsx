import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { messageOf, useSession } from './session'
import { Feedback } from './ui'

export default function ForgotPassword() {
  const { api } = useSession()
  const [email, setEmail] = useState('')
  const [challenge, setChallenge] = useState('')
  const [resetToken, setResetToken] = useState('')
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  useEffect(() => { api.warmAuth() }, [api])

  async function requestCode() {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await api.forgotPassword(email.trim())
      setChallenge(result.challenge)
      setResetToken('')
      setNotice('If an active account uses that email, a reset code will arrive shortly.')
    } catch (failure) {
      setError(messageOf(failure))
    } finally {
      setBusy(false)
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!challenge) {
      await requestCode()
      return
    }
    const form = new FormData(event.currentTarget)
    const password = String(form.get('password'))
    const confirmation = String(form.get('confirmation'))
    if (resetToken && password !== confirmation) {
      setError('The passwords don’t match.')
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      if (resetToken) {
        await api.resetPassword(challenge, resetToken, password, confirmation)
        setChallenge('')
        setResetToken('')
        setDone(true)
      } else {
        const result = await api.verifyResetCode(challenge, String(form.get('code')))
        setResetToken(result.reset_token)
      }
    } catch (failure) {
      setError(messageOf(failure))
    } finally {
      setBusy(false)
    }
  }

  return <section className="auth-layout content-width">
    <div className="auth-art" aria-hidden="true"><img src="/art/blue-room.webp" alt="" width="720" height="504" /></div>
    <div className="auth-form">
      <h1>{done ? 'Password updated' : 'Reset your password'}</h1>
      {done ? <p>Your old sessions have ended. Sign in with your new password.</p> : <>
        <p>{resetToken ? 'Code verified. Choose a new password.' : challenge ? 'Enter the six-digit code from your email.' : 'Enter the email address you use for Afterhours.'}</p>
        <form onSubmit={(event) => void submit(event)} className="field-stack">
          <fieldset disabled={busy} className="field-stack">
            {resetToken ? <>
              <label>New password<input name="password" type="password" autoComplete="new-password" minLength={8} required /></label>
              <label>Confirm new password<input name="confirmation" type="password" autoComplete="new-password" minLength={8} required /></label>
            </> : challenge
              ? <label>Reset code<input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required /></label>
              : <label>Email<input value={email} onChange={(event) => setEmail(event.target.value)} type="email"
                autoComplete="email" maxLength={254} required /></label>}
            <Feedback>{notice}</Feedback>
            <Feedback error>{error}</Feedback>
            <button type="submit" className="button button-accent">{busy ? 'Please wait…' : resetToken ? 'Save new password' : challenge ? 'Verify code' : 'Send reset code'}</button>
            {challenge && !resetToken && <button type="button" className="text-link justify-self-start" onClick={() => void requestCode()}>Request another code</button>}
            {resetToken && <button type="button" className="text-link justify-self-start" onClick={() => {
              setChallenge('')
              setResetToken('')
              setError('')
            }}>Start over</button>}
          </fieldset>
        </form>
      </>}
      <p><Link className="text-link" to="/login">{done ? 'Sign in' : 'Back to sign in'}</Link></p>
    </div>
  </section>
}
