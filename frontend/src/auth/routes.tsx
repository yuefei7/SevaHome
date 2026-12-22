import { Navigate, Outlet, useLocation } from 'react-router'
import type { Role } from '../api/auth'
import { useAuth } from './AuthContext'

export const HOME_BY_ROLE: Record<Role, string> = {
  customer: '/customer',
  provider: '/provider',
  admin: '/admin',
}

/** Lets one role through. This only tidies the interface; the API does the real check. */
export function RequireRole({ role }: { role: Role }) {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (user.role !== role) return <Navigate to={HOME_BY_ROLE[user.role]} replace />
  return <Outlet />
}

/** Login and registration pages: signed-in users go on to where they were heading. */
export function GuestOnly() {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Outlet />
  const from = (location.state as { from?: string } | null)?.from
  return <Navigate to={from ?? HOME_BY_ROLE[user.role]} replace />
}
