import { useCallback, useState } from 'react'
import { useSearchParams } from 'react-router'
import { listUsers, reactivateUser, suspendUser } from '../../api/admin'
import type { Role, User } from '../../api/auth'
import { SearchBox } from '../../components/SearchBox'
import {
  ErrorMessage,
  FilterButton,
  LoadError,
  Loading,
  Pager,
  secondaryButton,
  TextArea,
} from '../../components/ui'
import { formatDate, formatPhone } from '../../lib/format'
import { useForm } from '../../lib/useForm'
import { useLoad } from '../../lib/useLoad'

const PAGE_SIZE = 20

const FILTERS: { name: string; label: string; query: { role?: Role; active?: boolean } }[] = [
  { name: '', label: 'Everyone', query: {} },
  { name: 'customers', label: 'Customers', query: { role: 'customer' } },
  { name: 'workers', label: 'Workers', query: { role: 'provider' } },
  { name: 'admins', label: 'Admins', query: { role: 'admin' } },
  { name: 'suspended', label: 'Suspended', query: { active: false } },
]

const ROLE_LABEL: Record<Role, string> = {
  customer: 'Customer',
  provider: 'Worker',
  admin: 'Admin',
}

/** The search is in the address, so other pages can link to one person. */
export function UsersPage() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const filter = FILTERS.find(({ name }) => name === params.get('show')) ?? FILTERS[0]!
  const page = Math.max(1, Math.trunc(Number(params.get('page'))) || 1)
  const offset = (page - 1) * PAGE_SIZE
  const load = useCallback(
    () => listUsers({ ...filter.query, q: q || undefined, limit: PAGE_SIZE, offset }),
    [filter, q, offset],
  )
  const { state, reload, refresh } = useLoad(load)

  const show = (next: { q?: string; show?: string; page?: string }) => {
    const all = { q, show: filter.name, ...next }
    setParams(Object.fromEntries(Object.entries(all).filter(([, value]) => value)))
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Users</h1>
      <SearchBox label="Name, email or phone" value={q} onSearch={(text) => show({ q: text })} />
      <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Filter users">
        {FILTERS.map(({ name, label }) => (
          <FilterButton key={name} active={name === filter.name} onClick={() => show({ show: name })}>
            {label}
          </FilterButton>
        ))}
      </div>

      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <p className="py-16 text-center text-neutral-600">
          {q ? `Nobody here matches “${q}”.` : 'Nobody here yet.'}
        </p>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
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
                  <th scope="col">
                    <span className="sr-only">Action</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {state.data.items.map((user) => (
                  <Row key={user.id} user={user} onChanged={refresh} />
                ))}
              </tbody>
            </table>
          </div>
          <Pager
            offset={offset}
            pageSize={PAGE_SIZE}
            shown={state.data.items.length}
            total={state.data.total}
            onChange={(next) => show({ page: String(next / PAGE_SIZE + 1) })}
          />
        </>
      )}
    </div>
  )
}

function Row({ user, onChanged }: { user: User; onChanged: () => void }) {
  const [asking, setAsking] = useState(false)
  const name = user.full_name ?? user.email
  return (
    <>
      <tr className={`h-16 ${asking ? 'border-b-0!' : ''}`}>
        <td className="pr-6 font-semibold">{user.full_name ?? 'No name'}</td>
        <td className="pr-6">{ROLE_LABEL[user.role]}</td>
        <td className="pr-6">{user.email}</td>
        <td className="pr-6 tabular-nums">{formatPhone(user.phone)}</td>
        <td className="pr-6 tabular-nums">{formatDate(user.created_at)}</td>
        <td className={`pr-6 ${user.is_active ? '' : 'font-semibold text-red-700'}`}>
          {user.is_active ? 'Active' : 'Suspended'}
        </td>
        <td className="text-right">
          {user.role !== 'admin' && !asking && (
            <button
              type="button"
              className={secondaryButton}
              aria-label={`${user.is_active ? 'Suspend' : 'Let back in'}: ${name}`}
              onClick={() => setAsking(true)}
            >
              {user.is_active ? 'Suspend' : 'Let back in'}
            </button>
          )}
        </td>
      </tr>
      {asking && (
        <tr>
          <td colSpan={7} className="pb-6 whitespace-normal">
            <StatusForm
              user={user}
              name={name}
              onDone={() => {
                setAsking(false)
                onChanged()
              }}
              onCancel={() => setAsking(false)}
            />
          </td>
        </tr>
      )}
    </>
  )
}

/** Suspending cannot be fully undone, so both ways ask first. */
function StatusForm({
  user,
  name,
  onDone,
  onCancel,
}: {
  user: User
  name: string
  onDone: () => void
  onCancel: () => void
}) {
  const { errors, busy, onSubmit } = useForm(async (values) => {
    if (user.is_active) await suspendUser(user.id, values.reason!)
    else await reactivateUser(user.id)
    onDone()
  })
  return (
    <form onSubmit={onSubmit} className="max-w-xl space-y-4">
      {user.is_active ? (
        <>
          <p>
            {name} is signed out at once and cannot log in. Bookings that have not started are
            cancelled, and the other person is told. Letting {name} back in later does not bring
            those bookings back.
          </p>
          <TextArea
            label="Reason"
            name="reason"
            rows={2}
            autoFocus
            required
            minLength={5}
            maxLength={500}
            hint="Only administrators see this, under Activity."
            error={errors.fields.reason}
          />
        </>
      ) : (
        <p>{name} can log in and use the site again. Cancelled bookings stay cancelled.</p>
      )}
      {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
      <div className="flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={busy}
          className={`rounded-lg px-5 py-2.5 font-semibold text-white disabled:opacity-70 ${user.is_active ? 'bg-red-700 hover:bg-red-800' : 'bg-brand hover:bg-brand-dark'}`}
        >
          {user.is_active ? 'Suspend account' : 'Let back in'}
        </button>
        <button type="button" className={secondaryButton} disabled={busy} onClick={onCancel}>
          Go back
        </button>
      </div>
    </form>
  )
}
