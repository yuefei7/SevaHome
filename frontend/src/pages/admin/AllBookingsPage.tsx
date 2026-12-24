import { useCallback, useState } from 'react'
import { listAllBookings } from '../../api/admin'
import type { BookingStatus } from '../../api/bookings'
import { SearchBox } from '../../components/SearchBox'
import { FilterButton, LoadError, Loading, Pager } from '../../components/ui'
import { formatDay, formatRupees, formatTime } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'
import { STATUS_LABELS, StatusBadge } from '../bookings/StatusBadge'

const PAGE_SIZE = 20
const FILTERS = [undefined, ...(Object.keys(STATUS_LABELS) as BookingStatus[])]

export function AllBookingsPage() {
  const [status, setStatus] = useState<BookingStatus>()
  const [q, setQ] = useState('')
  const [offset, setOffset] = useState(0)
  const load = useCallback(
    () => listAllBookings({ status, q: q || undefined, limit: PAGE_SIZE, offset }),
    [status, q, offset],
  )
  const { state, reload } = useLoad(load)

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Bookings</h1>
      <SearchBox
        label="Name of the customer or worker"
        value={q}
        onSearch={(text) => {
          setQ(text)
          setOffset(0)
        }}
      />
      <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Filter by status">
        {FILTERS.map((filter) => (
          <FilterButton
            key={filter ?? 'all'}
            active={status === filter}
            onClick={() => {
              setStatus(filter)
              setOffset(0)
            }}
          >
            {filter ? STATUS_LABELS[filter] : 'All'}
          </FilterButton>
        ))}
      </div>

      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <p className="py-16 text-center text-neutral-600">No bookings here.</p>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
        <>
          <div className="mt-6 overflow-x-auto" tabIndex={0} role="region" aria-label="Booking list">
            <table className="w-full text-left whitespace-nowrap">
              <thead className="border-b border-neutral-300 text-sm text-neutral-600">
                <tr>
                  {['Job time', 'Service', 'Customer', 'Worker', 'District', 'Price', 'Status'].map(
                    (heading) => (
                      <th key={heading} scope="col" className="py-3 pr-6 font-semibold">
                        {heading}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {state.data.items.map((booking) => (
                  <tr key={booking.id}>
                    <td className="py-3.5 pr-6 tabular-nums">
                      {formatDay(booking.start)}
                      <span className="block text-sm text-neutral-600">
                        {formatTime(booking.start)} to {formatTime(booking.end)}
                      </span>
                    </td>
                    <td className="py-3.5 pr-6">{booking.service}</td>
                    <td className="py-3.5 pr-6">{booking.customer_name}</td>
                    <td className="py-3.5 pr-6">{booking.provider_name}</td>
                    <td className="py-3.5 pr-6">{booking.district}</td>
                    <td className="py-3.5 pr-6 font-semibold tabular-nums">
                      {formatRupees(booking.price_paisa)}
                    </td>
                    <td className="py-3.5 pr-6">
                      <StatusBadge status={booking.status} />
                    </td>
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
