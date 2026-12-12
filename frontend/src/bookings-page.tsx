import { useCallback, useState } from 'react'
import { ArrowUpRight, Ticket } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiError } from './api'
import { messageOf, useSession } from './session'
import { Empty, Feedback, hasStarted, priceOf, useRemote, when } from './ui'

export default function BookingsPage() {
  const { api } = useSession()
  const load = useCallback(() => api.bookings(), [api])
  const { data, setData, loading, error, reload } = useRemote(load)
  const [selected, setSelected] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')

  async function cancel(id: number) {
    setBusy(true)
    setActionError('')
    setNotice('')
    try {
      const updated = await api.cancel(id)
      setData((before) => before?.map((row) => row.id === id ? { ...row, ...updated } : row) || null)
      setSelected(null)
      setNotice('Booking cancelled. Your tickets have been returned.')
    } catch (failure) {
      setActionError(messageOf(failure))
      if (failure instanceof ApiError && [404, 409].includes(failure.status)) {
        setSelected(null)
        reload()
      }
    } finally {
      setBusy(false)
    }
  }

  return <section className="content-width inner-page">
    <h1>My bookings</h1>
    <Feedback>{notice}</Feedback>
    <Feedback error>{actionError}</Feedback>
    {error && <Feedback error>{error} <button className="text-link" onClick={reload}>Try again</button></Feedback>}
    {loading && !data && <p className="loading" role="status">Loading bookings…</p>}
    {!loading && !error && data?.length === 0 && <Empty title="No bookings yet">
      <Link className="button button-accent" to="/">Browse events <ArrowUpRight size={18} aria-hidden="true" /></Link>
    </Empty>}
    {Boolean(data?.length) && <ul className="record-list" aria-busy={loading}>
      {data?.map((booking) => <li className="record" key={booking.id}>
        <div className="record-icon"><Ticket size={29} aria-hidden="true" /></div>
        <div className="record-main">
          <Link to={`/events/${booking.event}`} className="record-title">{booking.event_name}</Link>
          <p><time dateTime={booking.event_starts_at}>{when(booking.event_starts_at)} IST</time></p>
          <p>{booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'} · {priceOf(booking.total_price)}</p>
        </div>
        <div className="record-actions">
          <span className={`record-status ${booking.status}`}>{booking.status === 'confirmed' ? 'Confirmed' : 'Cancelled'}</span>
          {booking.status === 'confirmed' && !hasStarted(booking.event_starts_at) && selected !== booking.id &&
            <button type="button" className="text-link" disabled={busy} onClick={() => { setActionError(''); setSelected(booking.id) }}>Cancel booking</button>}
          {selected === booking.id && <div className="confirmation-actions">
            <p>Cancel and return these tickets?</p>
            <button type="button" className="button button-danger" disabled={busy} onClick={() => void cancel(booking.id)}>
              {busy ? 'Cancelling…' : 'Confirm cancellation'}
            </button>
            <button type="button" className="text-link" disabled={busy} onClick={() => setSelected(null)}>Keep booking</button>
          </div>}
        </div>
      </li>)}
    </ul>}
  </section>
}
