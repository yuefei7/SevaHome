import { useCallback, useState } from 'react'
import { listUsers } from '../../api/admin'
import type { Role } from '../../api/auth'
import { LoadError, Loading } from '../../components/ui'
import { formatDate, formatPhone } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

const PAGE_SIZE = 20

const FILTERS: { label: string; role?: Role }[] = [
  { label: 'Everyone' },
  { label: 'Customers', role: 'customer' },
  { label: 'Workers', role: 'provider' },
  { label: 'Admins', role: 'admin' },
]

const ROLE_LABEL: Record<Role, string> = {
  customer: 'Customer',
  provider: 'Worker',
  admin: 'Admin',
}

const pageButton =
  'rounded-lg border border-neutral-400 px-4 py-2 font-semibold hover:bg-lavender disabled:opacity-40'

export function AdminDashboard() {
  const [role, setRole] = useState<Role>()
  const [offset, setOffset] = useState(0)
  const load = useCallback(() => listUsers({ role, limit: PAGE_SIZE, offset }), [role, offset])
  const { state, reload } = useLoad(load)

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Users</h1>
      <div className="mt-6 flex flex-wrap gap-2" role="group" aria-label="Filter by role">
        {FILTERS.map((filter) => (
          <button
            key={filter.label}
            type="button"
            aria-pressed={role === filter.role}
            onClick={() => {
              setRole(filter.role)
              setOffset(0)
            }}
            className="rounded-lg border border-neutral-400 px-4 py-2 font-semibold hover:bg-lavender aria-pressed:border-brand aria-pressed:bg-brand aria-pressed:text-white"
          >
            {filter.label}
          </button>
        ))}
      </div>

      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.total === 0 && (
        <p className="py-16 text-center text-neutral-600">No one has signed up here yet.</p>
      )}
      {state.status === 'done' && state.data.total > 0 && (
        <>
          <div className="mt-6 overflow-x-auto" tabIndex={0} role="region" aria-label="User list">
            <table className="w-full text-left whitespace-nowrap">
              <thead className="border-b border-neutral-300 text-sm text-neutral-600">
                <tr>
                  {['Name', 'Role', 'Email', 'Phone', 'Joined', 'Status'].map((heading) => (
                    <th key={heading} scope="col" className="py-3 pr-6 font-semibold">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {state.data.items.map((user) => (
                  <tr key={user.id}>
                    <td className="py-3.5 pr-6 font-semibold">{user.full_name ?? 'No name'}</td>
                    <td className="py-3.5 pr-6">{ROLE_LABEL[user.role]}</td>
                    <td className="py-3.5 pr-6">{user.email}</td>
                    <td className="py-3.5 pr-6 tabular-nums">{formatPhone(user.phone)}</td>
                    <td className="py-3.5 pr-6 tabular-nums">{formatDate(user.created_at)}</td>
                    <td className="py-3.5 pr-6">{user.is_active ? 'Active' : 'Suspended'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {state.data.total > PAGE_SIZE && (
            <div className="mt-6 flex items-center gap-4">
              <button
                type="button"
                className={pageButton}
                disabled={offset === 0}
                onClick={() => setOffset(offset - PAGE_SIZE)}
              >
                Previous
              </button>
              <span className="tabular-nums">
                {offset + 1} to {offset + state.data.items.length} of {state.data.total}
              </span>
              <button
                type="button"
                className={pageButton}
                disabled={offset + PAGE_SIZE >= state.data.total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
