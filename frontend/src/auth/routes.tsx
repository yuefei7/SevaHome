import { Navigate, Outlet, useLocation } from 'react-router'
import type { Role } from '../api/auth'
import { type Section, SectionNav } from '../components/SectionNav'
import { useAuth } from './AuthContext'

export const HOME_BY_ROLE: Record<Role, string> = {
  customer: '/customer',
  provider: '/provider',
  admin: '/admin',
}

/** Lets one role through. This only tidies the interface; the API does the real check. */
export function RequireRole({ role, sections }: { role: Role; sections?: Section[] }) {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  if (user.role !== role) return <Navigate to={HOME_BY_ROLE[user.role]} replace />
  return (
    <>
      {sections && <SectionNav label="Your account" sections={sections} />}
      <Outlet />
    </>
  )
}

/** Login and registration pages: signed-in users go on to where they were heading. */
export function GuestOnly() {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Outlet />
  // A new worker cannot be found until their ID is checked, so that comes first.
  if (location.pathname === '/register' && user.role === 'provider') {
    return <Navigate to="/provider/verification" replace />
  }
  const from = (location.state as { from?: string } | null)?.from
  return <Navigate to={from ?? HOME_BY_ROLE[user.role]} replace />
}
