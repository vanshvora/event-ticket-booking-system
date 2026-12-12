import { useCallback, useEffect, useState } from 'react'
import { ArrowDown, ArrowUpRight, Search, SlidersHorizontal } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { Event, Filters } from './api'
import { useSession } from './session'
import { Empty, EventCard, Feedback, useRemote } from './ui'

function Hero({ signedIn }: { signedIn: boolean }) {
  return <section className="hero">
    <picture className="hero-image">
      <source media="(max-width: 640px)" srcSet="/art/afterhours-small.webp" />
      <img src="/art/afterhours.webp" alt="" width="1440" height="960" fetchPriority="high" />
    </picture>
    <div className="hero-content">
      <p className="eyebrow hero-eyebrow"><span /> Live event tickets</p>
      <h1>GO WHERE<br />IT’S <em>LOUD.</em></h1>
      <p className="hero-description">Find your next night out. Discover live events and get your tickets in one place.</p>
      {signedIn
        ? <button className="button button-accent" onClick={() => document.getElementById('event-search')?.focus()}>
          Explore events <ArrowDown size={20} aria-hidden="true" />
        </button>
        : <Link className="button button-accent" to="/register">
          Create an account <ArrowUpRight size={20} aria-hidden="true" />
        </Link>}
    </div>
  </section>
}

function filterChoices(events: Event[], field: 'venue' | 'category') {
  const choices = new Map<string, string>()
  for (const event of events) {
    const label = event[field].trim()
    const key = label.toLowerCase()
    if (label && !choices.has(key)) choices.set(key, label)
  }
  return Array.from(choices.values()).sort((left, right) => left.localeCompare(right))
}

function EventBrowser() {
  const { api } = useSession()
  const [filters, setFilters] = useState<Filters>({})
  const [debounced, setDebounced] = useState(filters)
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(filters), 250)
    return () => window.clearTimeout(timer)
  }, [filters])
  const load = useCallback(async () => {
    const [catalogue, matches] = await Promise.all([api.events(), api.events(debounced)])
    const venue = debounced.venue?.toLowerCase()
    return {
      events: venue ? matches.filter((event) => event.venue.trim().toLowerCase() === venue) : matches,
      venues: filterChoices(catalogue, 'venue'),
      categories: filterChoices(catalogue, 'category'),
    }
  }, [api, debounced])
  const { data, loading, error, reload } = useRemote(load)
  const events = data?.events
  const active = Object.values(filters).some((value) => value?.trim())
  const change = (name: keyof Filters, value: string) => setFilters((before) => ({ ...before, [name]: value }))

  return <section className="catalog content-width" aria-labelledby="catalog-title">
    <div className="section-title">
      <h2 id="catalog-title">Upcoming events</h2>
      {events && !loading && !error && <p aria-live="polite">{events.length} {events.length === 1 ? 'event' : 'events'}</p>}
    </div>
    <form role="search" onSubmit={(event) => event.preventDefault()}>
      <div className="search-row">
        <label className="search-field">
          <Search size={21} aria-hidden="true" />
          <span className="sr-only">Search by name</span>
          <input id="event-search" type="search" placeholder="Search by event name" value={filters.name || ''}
            onChange={(event) => change('name', event.target.value)} />
        </label>
        {active && <button className="button button-outline" type="button" onClick={() => setFilters({})}>Clear filters</button>}
      </div>
      <details className="filters">
        <summary><SlidersHorizontal size={17} aria-hidden="true" /> More filters</summary>
        <div className="filter-fields">
          <label>Venue
            <select value={filters.venue || ''} onChange={(event) => change('venue', event.target.value)}>
              <option value="">All venues</option>
              {data?.venues.map((venue) => <option key={venue} value={venue}>{venue}</option>)}
            </select>
          </label>
          <label>Category
            <select value={filters.category || ''} onChange={(event) => change('category', event.target.value)}>
              <option value="">All categories</option>
              {data?.categories.map((category) => <option key={category} value={category}>{category}</option>)}
            </select>
          </label>
          <label>From date<input type="date" value={filters.date_from || ''} onChange={(event) => change('date_from', event.target.value)} /></label>
          <label>To date<input type="date" value={filters.date_to || ''} onChange={(event) => change('date_to', event.target.value)} /></label>
          <label>Min price<input type="number" min="0" step=".01" placeholder="e.g. 500" value={filters.min_price || ''} onChange={(event) => change('min_price', event.target.value)} /></label>
          <label>Max price<input type="number" min="0" step=".01" placeholder="e.g. 2000" value={filters.max_price || ''} onChange={(event) => change('max_price', event.target.value)} /></label>
        </div>
      </details>
    </form>
    <div aria-busy={loading}>
      {error && <Feedback error>{error} <button className="text-link" onClick={reload}>Try again</button></Feedback>}
      {loading && !data && <p className="loading" role="status">Loading events…</p>}
      {!loading && !error && events?.length === 0 && <Empty title={active ? 'No matching events' : 'No upcoming events yet'}>
        <p>{active ? 'Try a different name, venue, category, date or price.' : 'New events will appear here when they’re added.'}</p>
      </Empty>}
      {!error && Boolean(events?.length) && <div className="event-grid">{events?.map((event) => <EventCard key={event.id} event={event} />)}</div>}
    </div>
  </section>
}

export default function Discover() {
  const { account, checking } = useSession()
  return <>
    <Hero signedIn={Boolean(account)} />
    {account ? <EventBrowser /> : <section className="guest-catalog content-width">
      <h2>Find your next event</h2>
      <p>Sign in to view upcoming events, find a show by venue or category, and manage your tickets.</p>
      <Link className="button button-outline" to="/login">Sign in <ArrowUpRight size={18} aria-hidden="true" /></Link>
      {checking && <span className="sr-only" role="status">Restoring your session</span>}
    </section>}
  </>
}
