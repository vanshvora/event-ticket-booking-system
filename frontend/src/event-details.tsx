import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowLeft, ArrowRight, CalendarDays, Check, MapPin, Minus, Plus, Ticket } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ApiError } from './api'
import type { Booking } from './api'
import { messageOf, useSession } from './session'
import { Artwork, Empty, Feedback, hasStarted, isAvailable, priceOf, useRemote, when } from './ui'

function EventDetailsView({ id }: { id: number }) {
  const { api } = useSession()
  const load = useCallback(() => api.event(id), [api, id])
  const { data: event, loading, error, reload } = useRemote(load)
  const [quantity, setQuantity] = useState('1')
  const [booking, setBooking] = useState<Booking | null>(null)
  const [busy, setBusy] = useState(false)
  const [bookingError, setBookingError] = useState('')
  const tickets = Number(quantity)
  const valid = Boolean(event && Number.isInteger(tickets) && tickets >= 1 && tickets <= event.seats_available)

  async function submit(form: FormEvent<HTMLFormElement>) {
    form.preventDefault()
    if (!event || !valid || busy) return
    setBusy(true)
    setBookingError('')
    try {
      setBooking(await api.book(id, tickets))
    } catch (failure) {
      setBookingError(messageOf(failure))
      if (failure instanceof ApiError && [400, 404, 409].includes(failure.status)) reload()
    } finally {
      setBusy(false)
    }
  }

  return <section className="content-width inner-page">
    <Link to="/" className="back-link"><ArrowLeft size={17} aria-hidden="true" /> All events</Link>
    {error && <Feedback error>{error} <button className="text-link" onClick={reload}>Try again</button></Feedback>}
    {!event && loading && <p className="loading" role="status">Loading event…</p>}
    {event && <div className="details-layout">
      <div>
        <Artwork event={event} eager />
        <h1>{event.name}</h1>
        <div className="event-meta">
          <p><CalendarDays size={19} aria-hidden="true" /><time dateTime={event.starts_at}>{when(event.starts_at)} IST</time></p>
          <p><MapPin size={19} aria-hidden="true" />{event.venue}</p>
        </div>
      </div>
      <div className="ticket-panel">
        {booking ? <div className="confirmation" role="status">
          <Check size={32} aria-hidden="true" />
          <h2>Booking confirmed</h2>
          <p>{booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'} · {priceOf(booking.total_price)}</p>
          <Link className="button button-accent" to="/bookings">View my bookings <ArrowRight size={18} aria-hidden="true" /></Link>
        </div> : <>
          <h2><Ticket aria-hidden="true" /> Tickets</h2>
          <p className="ticket-price">{priceOf(event.ticket_price)} <span>per ticket</span></p>
          <Feedback error>{bookingError}</Feedback>
          {isAvailable(event) ? <form onSubmit={submit} className="field-stack">
            <p className="availability" aria-live="polite">{event.seats_available} available</p>
            <label htmlFor="quantity">Ticket quantity</label>
            <div className="stepper">
              <button type="button" aria-label="Remove a ticket" disabled={busy || tickets <= 1}
                onClick={() => setQuantity(String(Math.max(1, tickets - 1)))}><Minus size={18} /></button>
              <input id="quantity" type="number" min="1" max={event.seats_available} step="1"
                value={quantity} onChange={(change) => setQuantity(change.target.value)} required disabled={busy} />
              <button type="button" aria-label="Add a ticket" disabled={busy || tickets >= event.seats_available}
                onClick={() => setQuantity(String(Math.min(event.seats_available, tickets + 1)))}><Plus size={18} /></button>
            </div>
            <div className="ticket-total"><span>Total</span><strong>{valid ? priceOf(tickets * Number(event.ticket_price)) : '—'}</strong></div>
            <button className="button button-accent" type="submit" disabled={!valid || busy || loading || Boolean(error)}>
              {busy ? 'Booking…' : 'Confirm booking'} <ArrowRight size={18} aria-hidden="true" />
            </button>
          </form> : <Feedback>{hasStarted(event.starts_at) ? 'This event has started. Booking is closed.' : 'Sold out'}</Feedback>}
        </>}
      </div>
    </div>}
  </section>
}

export default function EventDetails() {
  const { id } = useParams()
  const eventId = Number(id)
  if (!Number.isSafeInteger(eventId) || eventId < 1) return <div className="content-width inner-page">
    <Empty title="Event not found"><Link className="text-link" to="/">Browse events</Link></Empty>
  </div>
  return <EventDetailsView key={eventId} id={eventId} />
}
