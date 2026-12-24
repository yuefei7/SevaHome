import { House } from 'lucide-react'
import { useState } from 'react'
import { Link, Outlet } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import { HOME_BY_ROLE } from '../auth/routes'
import { LoadError, Loading } from './ui'

const linkStyle = 'rounded-lg px-2 py-2 text-sm font-semibold hover:bg-lavender sm:px-4 sm:text-base'

function AccountLinks() {
  const { user, logOut } = useAuth()
  const [failed, setFailed] = useState(false)

  if (!user) {
    return (
      <>
        <Link to="/login" className={linkStyle}>
          Log in
        </Link>
        <Link
          to="/register"
          className="rounded-lg bg-brand px-3 py-2 text-sm font-semibold text-white hover:bg-brand-dark sm:px-4 sm:text-base"
        >
          Sign up
        </Link>
      </>
    )
  }
  return (
    <>
      {failed && (
        <span role="alert" className="text-sm text-red-700">
          Could not log out. Try again.
        </span>
      )}
      <Link to={HOME_BY_ROLE[user.role]} className={linkStyle}>
        My account
      </Link>
      <button
        type="button"
        className={linkStyle}
        onClick={() => {
          setFailed(false)
          logOut().catch(() => setFailed(true))
        }}
      >
        Log out
      </button>
    </>
  )
}

export function Layout() {
  const { status, retry } = useAuth()
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-neutral-200">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3 sm:px-6">
          <Link to="/" className="flex items-center gap-2 font-bold whitespace-nowrap sm:text-lg">
            <span className="grid size-9 place-items-center rounded-lg bg-brand text-white">
              <House className="size-5" aria-hidden />
            </span>
            Sewa Home
          </Link>
          <nav aria-label="Main" className="flex items-center gap-1 whitespace-nowrap">
            <Link to="/workers" className={linkStyle}>
              Find workers
            </Link>
            {status === 'ready' && <AccountLinks />}
          </nav>
        </div>
      </header>
      <main className="flex flex-1 flex-col">
        {status === 'loading' && <Loading />}
        {status === 'offline' && <LoadError onRetry={retry} />}
        {status === 'ready' && <Outlet />}
      </main>
    </div>
  )
}
