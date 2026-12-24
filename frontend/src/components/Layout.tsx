import { Bell, House, type LucideIcon, MessageCircle } from 'lucide-react'
import { useState } from 'react'
import { Link, Outlet } from 'react-router'
import type { User } from '../api/auth'
import { getUnread } from '../api/notifications'
import { useAuth } from '../auth/AuthContext'
import { HOME_BY_ROLE } from '../auth/routes'
import { useLoad } from '../lib/useLoad'
import { useLiveEvents } from '../live/LiveContext'
import { LiveToast } from './LiveToast'
import { CountBadge, LoadError, Loading } from './ui'

const linkStyle = 'rounded-lg px-2 py-2 text-sm font-semibold hover:bg-lavender sm:px-4 sm:text-base'

function IconLink({
  to,
  label,
  icon: Icon,
  count,
}: {
  to: string
  label: string
  icon: LucideIcon
  count: number
}) {
  return (
    <Link to={to} title={label} className="relative rounded-lg p-2 hover:bg-lavender">
      <Icon className="size-6" aria-hidden />
      <span className="sr-only">{label}</span>
      {count > 0 && (
        <span className="absolute -top-0.5 -right-0.5">
          <CountBadge count={count} label="new" />
        </span>
      )}
    </Link>
  )
}

/** Messages and notifications, with how many are new. */
function LiveLinks({ user }: { user: User }) {
  const { state, refresh } = useLoad(getUnread)
  useLiveEvents(({ type }) => {
    if (
      type === 'connected' ||
      type.startsWith('message.') ||
      type.startsWith('notification.')
    ) {
      refresh()
    }
  })
  const unread = state.status === 'done' ? state.data : { messages: 0, notifications: 0 }
  const home = HOME_BY_ROLE[user.role]
  return (
    <>
      <IconLink
        to={`${home}/messages`}
        label="Messages"
        icon={MessageCircle}
        count={unread.messages}
      />
      <IconLink
        to={`${home}/notifications`}
        label="Notifications"
        icon={Bell}
        count={unread.notifications}
      />
      <LiveToast user={user} />
    </>
  )
}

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
      {user.role !== 'admin' && <LiveLinks key={user.id} user={user} />}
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
