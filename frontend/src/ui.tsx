import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ArrowUpRight, CircleAlert, Ticket } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { Event } from './api'
import { messageOf } from './session'

const timezone = 'Asia/Kolkata'
const currency = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 })
const dateTime = new Intl.DateTimeFormat('en-IN', {
  timeZone: timezone, weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit',
})
const eventDate = new Intl.DateTimeFormat('en-IN', { timeZone: timezone, day: 'numeric', month: 'short' })

export const priceOf = (amount: string | number) => currency.format(Number(amount))
export const when = (time: string) => dateTime.format(new Date(time))
export const shortDate = (time: string) => eventDate.format(new Date(time))
export const hasStarted = (time: string) => new Date(time).valueOf() <= Date.now()
export const isAvailable = (event: Event) => event.seats_available > 0 && !hasStarted(event.starts_at)

export function useRemote<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [version, setVersion] = useState(0)
  const reload = () => setVersion((value) => value + 1)

  useEffect(() => {
    let live = true
    setLoading(true)
    setError('')
    load().then((result) => {
      if (live) setData(result)
    }).catch((error: unknown) => {
      if (live) setError(messageOf(error))
    }).finally(() => {
      if (live) setLoading(false)
    })
    return () => { live = false }
  }, [load, version])

  return { data, setData, loading, error, reload }
}

export function Feedback({ children, error = false }: { children: ReactNode; error?: boolean }) {
  if (!children) return null
  return <div className={error ? 'feedback error' : 'feedback'} role={error ? 'alert' : 'status'}>
    {error && <CircleAlert size={19} aria-hidden="true" />}
    <span>{children}</span>
  </div>
}

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return <div className="empty">
    <Ticket size={30} aria-hidden="true" />
    <h2>{title}</h2>
    {children}
  </div>
}

export function Artwork({ event, eager = false }: { event: Event; eager?: boolean }) {
  const category = event.category.toLowerCase()
  const cool = /jazz|classical|theatre|theater|comedy|art/.test(category)
  return <div className={cool ? 'artwork artwork-cool' : 'artwork'}>
    <img src={cool ? '/art/blue-room.webp' : '/art/live-room.webp'} alt=""
      loading={eager ? 'eager' : 'lazy'} decoding="async" width="720" height="504" />
    <span>{event.category}</span>
  </div>
}

export function EventCard({ event }: { event: Event }) {
  const detailsPath = `/events/${event.id}`
  const bookLabel = `Book ${event.name}`
  return <article className="event-card">
    <Link className="event-card-details" to={detailsPath}>
      <Artwork event={event} />
      <div className="event-card-info">
        <div className="event-date">{shortDate(event.starts_at)}</div>
        <div className="min-w-0">
          <h3>{event.name}</h3>
          <p>{event.venue}</p>
          <p className="event-price">{event.seats_available ? priceOf(event.ticket_price) : 'Sold out'}</p>
        </div>
        <ArrowUpRight size={20} aria-hidden="true" />
      </div>
    </Link>
    {isAvailable(event)
      ? <Link className="button button-accent event-book" to={detailsPath} aria-label={bookLabel}>Book</Link>
      : <button className="button button-outline event-book" type="button" aria-label={bookLabel} disabled>Book</button>}
  </article>
}
