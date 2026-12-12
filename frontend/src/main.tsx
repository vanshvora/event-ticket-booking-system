import { lazy, Suspense, useEffect } from 'react'
import type { ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowUpRight, LogOut, Ticket } from 'lucide-react'
import { HashRouter, Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import Discover from './discover'
import { SessionProvider, useSession } from './session'
import { Empty, Feedback } from './ui'
import './styles.css'

const AuthPage = lazy(() => import('./auth-page'))
const ForgotPassword = lazy(() => import('./forgot-password'))
const EventDetails = lazy(() => import('./event-details'))
const BookingsPage = lazy(() => import('./bookings-page'))
const AdminPage = lazy(() => import('./admin-page'))

function Protected({ children, staff = false }: { children: ReactNode; staff?: boolean }) {
  const { account, checking, sessionError } = useSession()
  const location = useLocation()
  if (checking) return <p className="content-width loading" role="status">Restoring your session…</p>
  if (sessionError && !account) return <div className="content-width inner-page">
    <Empty title="Could not restore your session"><Link to="/login" className="text-link">Sign in again</Link></Empty>
  </div>
  if (!account) return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />
  if (staff && !account.is_staff) return <div className="content-width inner-page">
    <Empty title="Staff access only"><Link to="/" className="text-link">Back to events</Link></Empty>
  </div>
  return children
}

function Header() {
  const { account } = useSession()
  const navigate = useNavigate()
  return <header className="site-header">
    <div className="nav-inner">
      <Link className="brand" to="/" aria-label="Afterhours home"><Ticket size={25} aria-hidden="true" /> AFTER<span>HOURS</span></Link>
      <nav aria-label="Primary navigation">
        <NavLink to="/" end>Discover</NavLink>
        {account && <NavLink to="/bookings">My bookings</NavLink>}
        {account?.is_staff && <NavLink to="/manage">Manage events</NavLink>}
      </nav>
      <div className="nav-actions">
        {account
          ? <button className="nav-signout" type="button" onClick={() => navigate('/sign-out', { replace: true })}>
              Sign out <LogOut size={16} aria-hidden="true" />
            </button>
          : <Link className="nav-signin" to="/login">Sign in <ArrowUpRight size={17} aria-hidden="true" /></Link>}
      </div>
    </div>
  </header>
}

function SignOut() {
  const { signOut } = useSession()
  const navigate = useNavigate()
  useEffect(() => {
    signOut()
    navigate('/', { replace: true })
  }, [navigate, signOut])
  return <p className="content-width loading" role="status">Signing out…</p>
}

function App() {
  const { expired, sessionError, retrySession } = useSession()
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
    document.title = pathname === '/' ? 'Afterhours | Live event tickets' : 'Afterhours | Find your next event'
  }, [pathname])

  return <>
    <a className="skip" href="#main" onClick={(event) => { event.preventDefault(); document.getElementById('main')?.focus() }}>Skip to content</a>
    <Header />
    <main id="main" tabIndex={-1}>
      {(expired || sessionError) && <div className="content-width session-message">
        <Feedback error>{expired ? 'Your session expired. Sign in to continue.' : sessionError}{' '}
          {sessionError && <button className="text-link" onClick={retrySession}>Try again</button>}
        </Feedback>
      </div>}
      <Suspense fallback={<p className="content-width loading" role="status">Loading page…</p>}>
        <Routes>
          <Route path="/" element={<Discover />} />
          <Route path="/login" element={<AuthPage key="login" />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/register" element={<AuthPage key="register" register />} />
          <Route path="/sign-out" element={<SignOut />} />
          <Route path="/events/:id" element={<Protected><EventDetails /></Protected>} />
          <Route path="/bookings" element={<Protected><BookingsPage /></Protected>} />
          <Route path="/manage" element={<Protected staff><AdminPage /></Protected>} />
          <Route path="*" element={<div className="content-width inner-page"><Empty title="Page not found">
            <Link to="/" className="text-link">Back to events</Link>
          </Empty></div>} />
        </Routes>
      </Suspense>
    </main>
    <footer className="site-footer">
      <div className="content-width footer-inner">
        <Link to="/" className="brand" aria-label="Afterhours"><Ticket size={21} aria-hidden="true" /> AFTER<span>HOURS</span></Link>
        <Link to="/" className="footer-link">Discover events <ArrowUpRight size={16} aria-hidden="true" /></Link>
      </div>
    </footer>
  </>
}

createRoot(document.getElementById('root')!).render(<HashRouter><SessionProvider><App /></SessionProvider></HashRouter>)
