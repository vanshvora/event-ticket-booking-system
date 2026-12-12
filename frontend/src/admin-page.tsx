import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { Plus } from 'lucide-react'
import type { Event, EventMetadata } from './api'
import { messageOf, useSession } from './session'
import { Empty, Feedback, priceOf, useRemote, when } from './ui'

type Action = { kind: 'create' } | { kind: 'edit' | 'seats' | 'delete'; event: Event }

function istInput(value: string) {
  return new Date(Date.parse(value) + 330 * 60_000).toISOString().slice(0, 16)
}

function eventInput(form: FormData): EventMetadata {
  return {
    event_code: String(form.get('event_code')).trim(),
    name: String(form.get('name')).trim(),
    venue: String(form.get('venue')).trim(),
    category: String(form.get('category')).trim(),
    starts_at: `${form.get('starts_at')}:00+05:30`,
    ticket_price: String(form.get('ticket_price')),
  }
}

function AdminEditor({ action, busy, error, close, save }: {
  action: Action; busy: boolean; error: string; close: () => void; save: (data: FormData) => void;
}) {
  const event = action.kind === 'create' ? undefined : action.event
  const editing = action.kind === 'create' || action.kind === 'edit'
  const title = { create: 'New event', edit: 'Edit event', seats: 'Add seats', delete: 'Delete event' }[action.kind]
  const submitText = { create: 'Save event', edit: 'Save event', seats: 'Confirm seat increase', delete: 'Confirm deletion' }[action.kind]

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!busy) save(new FormData(event.currentTarget))
  }

  return <section className="admin-editor" aria-labelledby="admin-editor-title">
    <h2 id="admin-editor-title">{title}</h2>
    <form onSubmit={submit}>
      <fieldset className="field-stack" disabled={busy}>
        {editing && <>
          <div className="field-pair">
            <label>Event code<input name="event_code" defaultValue={event?.event_code} required maxLength={32} /></label>
            <label>Event name<input name="name" defaultValue={event?.name} required maxLength={200} /></label>
          </div>
          <div className="field-pair">
            <label>Venue<input name="venue" defaultValue={event?.venue} required maxLength={200} /></label>
            <label>Category<input name="category" defaultValue={event?.category} required maxLength={80} /></label>
          </div>
          <label>Starts at<input name="starts_at" type="datetime-local" aria-describedby="editor-timezone"
            defaultValue={event && istInput(event.starts_at)} required /></label>
          <p id="editor-timezone" className="small-note">Time in Asia/Kolkata (IST).</p>
          <div className="field-pair">
            <label>Ticket price<input name="ticket_price" type="number" min="0" max="99999999.99" step=".01"
              defaultValue={event?.ticket_price} required /></label>
            {action.kind === 'create' && <label>Available seats<input name="seats_available" type="number"
              min="0" max="2147483647" step="1" required /></label>}
          </div>
        </>}
        {action.kind === 'seats' && <>
          <p>Add seats to <strong>{event?.name}</strong>.</p>
          <label>Seats to add<input name="seats" type="number" min="1" max="2147483647" step="1" required /></label>
        </>}
        {action.kind === 'delete' && <p>Delete <strong>{event?.name}</strong>? Events with bookings cannot be deleted.</p>}
        <Feedback error>{error}</Feedback>
        <div className="flex flex-wrap items-center gap-3">
          <button className={`button ${action.kind === 'delete' ? 'button-danger' : 'button-accent'}`} type="submit">{busy ? 'Saving…' : submitText}</button>
          <button className="text-link" type="button" onClick={close}>Close form</button>
        </div>
      </fieldset>
    </form>
  </section>
}

export default function AdminPage() {
  const { api } = useSession()
  const load = useCallback(() => api.managedEvents(), [api])
  const { data, loading, error, reload } = useRemote(load)
  const [action, setAction] = useState<Action | null>(null)
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  function open(next: Action) {
    setNotice('')
    setActionError('')
    setAction(next)
    requestAnimationFrame(() => document.getElementById('admin-editor-title')?.scrollIntoView({ block: 'nearest' }))
  }

  async function save(form: FormData) {
    if (!action || busy) return
    setActionError('')
    setBusy(true)
    try {
      if (action.kind === 'create') await api.createEvent({ ...eventInput(form), seats_available: Number(form.get('seats_available')) })
      else if (action.kind === 'edit') await api.updateEvent(action.event.id, eventInput(form))
      else if (action.kind === 'seats') await api.addSeats(action.event.id, Number(form.get('seats')))
      else await api.deleteEvent(action.event.id)
      setNotice({ create: 'Event created.', edit: 'Event saved.', seats: 'Seats added.', delete: 'Event deleted.' }[action.kind])
      setAction(null)
      reload()
    } catch (failure) {
      setActionError(messageOf(failure))
    } finally {
      setBusy(false)
    }
  }

  return <section className="content-width inner-page">
    <div className="section-title">
      <h1>Manage events</h1>
      <button type="button" className="button button-accent" onClick={() => open({ kind: 'create' })} disabled={busy}><Plus size={18} aria-hidden="true" /> New event</button>
    </div>
    <Feedback>{notice}</Feedback>
    {action && <AdminEditor key={action.kind === 'create' ? 'new' : `${action.kind}-${action.event.id}`}
      action={action} error={actionError} busy={busy} close={() => setAction(null)} save={(form) => void save(form)} />}
    {error && <Feedback error>{error} <button className="text-link" onClick={reload}>Try again</button></Feedback>}
    {loading && !data && <p className="loading" role="status">Loading events…</p>}
    {!loading && !error && data?.length === 0 && <Empty title="No events yet"><p>Create an event to start selling tickets.</p></Empty>}
    {Boolean(data?.length) && <ul className="record-list" aria-busy={loading}>
      {data?.map((event) => <li className="record admin-record" key={event.id}>
        <div className="record-main">
          <h2 className="record-title">{event.name}</h2>
          <p>{event.event_code} · {event.category} · {event.venue}</p>
          <p>{when(event.starts_at)} IST · {priceOf(event.ticket_price)}</p>
          <p>{event.seats_available} {event.seats_available === 1 ? 'seat' : 'seats'} available</p>
        </div>
        <div className="record-actions">
          <button type="button" className="button button-outline" disabled={busy} onClick={() => open({ kind: 'edit', event })}>Edit</button>
          <button type="button" className="button button-outline" disabled={busy} onClick={() => open({ kind: 'seats', event })}>Add seats</button>
          <button type="button" className="text-link delete-link" disabled={busy} onClick={() => open({ kind: 'delete', event })}>Delete</button>
        </div>
      </li>)}
    </ul>}
  </section>
}
