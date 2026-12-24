import { useCallback } from 'react'
import { Link, useSearchParams } from 'react-router'
import { type Booking, listBookings } from '../../api/bookings'
import { useAuth } from '../../auth/AuthContext'
import { FilterButton, LoadError, Loading, Pager } from '../../components/ui'
import { formatDay, formatHours, formatRupees, formatTime } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'
import { useLiveEvents } from '../../live/LiveContext'
import { StatusBadge } from './StatusBadge'

const PAGE_SIZE = 10

/** The same list for customers and workers. The API returns only their own bookings. */
export function BookingsPage() {
  const isCustomer = useAuth().user?.role === 'customer'
  const [params, setParams] = useSearchParams()
  const past = params.has('past')
  const page = Math.max(1, Math.trunc(Number(params.get('page'))) || 1)
  const offset = (page - 1) * PAGE_SIZE
  const load = useCallback(
    () => listBookings({ open: !past, limit: PAGE_SIZE, offset }),
    [past, offset],
  )
  const { state, reload, refresh } = useLoad(load)
  useLiveEvents(({ type }) => {
    if (type === 'connected' || type.startsWith('booking.')) refresh()
  })

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Bookings</h1>
      <div className="mt-6 flex gap-2">
        <FilterButton active={!past} onClick={() => setParams({})}>
          Open
        </FilterButton>
        <FilterButton active={past} onClick={() => setParams({ past: '1' })}>
          Past
        </FilterButton>
      </div>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <div className="py-16 text-center">
          <p className="text-lg font-semibold">{past ? 'No past bookings' : 'No open bookings'}</p>
          {isCustomer ? (
            <Link
              to="/workers"
              className="mt-2 inline-block font-semibold text-brand underline underline-offset-2"
            >
              Find a worker
            </Link>
          ) : (
            <p className="mt-1 text-neutral-600">Requests from customers appear here.</p>
          )}
        </div>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
        <>
          <ul className="mt-6 divide-y divide-neutral-200 border-y border-neutral-200">
            {state.data.items.map((booking) => (
              <Row key={booking.id} booking={booking} isCustomer={isCustomer} />
            ))}
          </ul>
          <Pager
            offset={offset}
            pageSize={PAGE_SIZE}
            shown={state.data.items.length}
            total={state.data.total}
            onChange={(next) =>
              setParams({ ...(past && { past: '1' }), page: String(next / PAGE_SIZE + 1) })
            }
          />
        </>
      )}
    </div>
  )
}

function Row({ booking, isCustomer }: { booking: Booking; isCustomer: boolean }) {
  return (
    <li className="relative flex flex-col gap-3 py-5 hover:bg-neutral-50 sm:flex-row sm:items-center sm:justify-between sm:px-3">
      <div className="min-w-0">
        <h2 className="text-lg font-semibold break-words">
          {/* The link covers the whole row. */}
          <Link to={booking.id} className="after:absolute after:inset-0">
            {booking.category.name}{' '}
            {isCustomer ? `with ${booking.provider_name}` : `for ${booking.customer_name}`}
          </Link>
        </h2>
        <p className="mt-0.5">
          {formatDay(booking.start)}, {formatTime(booking.start)} to {formatTime(booking.end)}
        </p>
        <p className="mt-0.5 text-sm text-neutral-600">
          {booking.district}, {formatHours(booking.hours)}, {formatRupees(booking.price_paisa)}
        </p>
      </div>
      <div className="shrink-0">
        <StatusBadge status={booking.status} />
      </div>
    </li>
  )
}
