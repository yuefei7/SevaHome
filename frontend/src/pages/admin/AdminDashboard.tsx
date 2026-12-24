import { useCallback, useState } from 'react'
import { listUsers } from '../../api/admin'
import type { Role } from '../../api/auth'
import { FilterButton, LoadError, Loading, Pager } from '../../components/ui'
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
          <FilterButton
            key={filter.label}
            active={role === filter.role}
            onClick={() => {
              setRole(filter.role)
              setOffset(0)
            }}
          >
            {filter.label}
          </FilterButton>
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
          <Pager
            offset={offset}
            pageSize={PAGE_SIZE}
            shown={state.data.items.length}
            total={state.data.total}
            onChange={setOffset}
          />
        </>
      )}
    </div>
  )
}
