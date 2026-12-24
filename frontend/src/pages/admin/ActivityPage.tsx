import { useCallback, useState } from 'react'
import { type Activity, listActivity } from '../../api/admin'
import { LoadError, Loading, Pager } from '../../components/ui'
import { formatDay, formatRupees, formatTime } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

const PAGE_SIZE = 20

/** What an entry says, after the administrator's email. */
function describe({ action, target, details }: Activity): string {
  // A deleted service has no row to take its name from, but the entry kept it.
  const name = target ?? (typeof details.name === 'string' ? details.name : 'a deleted entry')
  switch (action) {
    case 'user.suspend':
      return `suspended ${name}`
    case 'user.reactivate':
      return `let ${name} back in`
    case 'verification.view_document':
      return `opened the ID of ${name}`
    case 'verification.approved':
      return `approved the ID of ${name}`
    case 'verification.rejected':
      return `rejected the ID of ${name}`
    case 'complaint.resolved':
      return `resolved a complaint from ${name}`
    case 'complaint.dismissed':
      return `dismissed a complaint from ${name}`
    case 'review.hide':
      return `hid a review by ${name}`
    case 'review.show':
      return `showed a review by ${name} again`
    case 'commission.paid':
      return `marked ${formatRupees(Number(details.amount_paisa))} of commission from ${name} as paid`
    case 'category.create':
      return `added the service ${name}`
    case 'category.update':
      if (details.is_active === false) return `hid the service ${name}`
      if (details.is_active === true) return `showed the service ${name} again`
      return `changed the service ${name}`
    case 'category.delete':
      return `deleted the service ${name}`
    default:
      return `${action}: ${name}`
  }
}

function extra({ action, details }: Activity): string | null {
  if (action !== 'user.suspend') return null
  const count = Number(details.cancelled_bookings)
  const bookings = count === 1 ? '1 booking was cancelled.' : `${count} bookings were cancelled.`
  return `Reason: ${String(details.reason)}${count > 0 ? `\n${bookings}` : ''}`
}

export function ActivityPage() {
  const [offset, setOffset] = useState(0)
  const load = useCallback(() => listActivity({ limit: PAGE_SIZE, offset }), [offset])
  const { state, reload } = useLoad(load)

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Activity</h1>
      <p className="mt-2 text-neutral-600">
        What administrators did, latest first. It cannot be changed.
      </p>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <p className="py-16 text-center text-neutral-600">Nothing has happened yet.</p>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
        <>
          <ul className="mt-6 divide-y divide-neutral-200 border-y border-neutral-200">
            {state.data.items.map((item) => {
              const more = extra(item)
              return (
                <li key={item.id} className="py-4">
                  <p className="break-words">
                    <span className="font-semibold">{item.admin_email}</span> {describe(item)}
                  </p>
                  {more && <p className="break-words whitespace-pre-line">{more}</p>}
                  <p className="mt-0.5 text-sm text-neutral-600">
                    {formatDay(item.created_at)}, {formatTime(item.created_at)}
                  </p>
                </li>
              )
            })}
          </ul>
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
