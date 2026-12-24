import { ChevronRight } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { Link } from 'react-router'
import { type Analytics, getAnalytics } from '../../api/admin'
import type { BookingStatus } from '../../api/bookings'
import { LoadError, Loading } from '../../components/ui'
import { formatRupees } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'
import { STATUS_LABELS } from '../bookings/StatusBadge'

export function OverviewPage() {
  const { state, reload } = useLoad(getAnalytics)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  const numbers = state.data
  const total = Object.values(numbers.bookings).reduce((sum, count) => sum + count, 0)

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Overview</h1>
      <div className="mt-6 grid gap-3 sm:grid-cols-2">
        <Waiting to="/admin/verifications" count={numbers.ids_waiting} one="ID" many="IDs" />
        <Waiting
          to="/admin/complaints"
          count={numbers.open_complaints}
          one="complaint"
          many="complaints"
        />
      </div>

      <dl className="mt-10 grid grid-cols-2 gap-x-6 gap-y-8 lg:grid-cols-4">
        <Figure label="Customers" value={numbers.customers.toLocaleString('en-IN')} />
        <Figure
          label="Workers"
          value={numbers.workers.toLocaleString('en-IN')}
          note={`${numbers.verified_workers} verified`}
        />
        <Figure label="Bookings" value={total.toLocaleString('en-IN')} />
        <Figure
          label="Average rating"
          value={numbers.rating_avg === null ? 'None yet' : `${numbers.rating_avg.toFixed(1)} of 5`}
          note={numbers.rating_count === 1 ? '1 review' : `${numbers.rating_count} reviews`}
        />
        <Figure label="Value of finished jobs" value={formatRupees(numbers.finished_value_paisa)} />
        <Figure
          label="Commission"
          value={formatRupees(numbers.commission_paisa)}
          note={`${formatRupees(numbers.commission_owed_paisa)} still owed by workers`}
        />
        <Figure
          label="Suspended accounts"
          value={numbers.suspended_users.toLocaleString('en-IN')}
        />
      </dl>

      <div className="mt-14">
        <DayChart days={numbers.days} />
      </div>
      <div className="mt-12 grid gap-12 lg:grid-cols-2">
        <Bars
          title="Most requested services"
          subtitle="Last 30 days"
          rows={numbers.services.map(({ service, bookings }) => [service, bookings])}
          empty="No bookings in the last 30 days."
        />
        <Bars
          title="Bookings by status"
          subtitle="All bookings"
          rows={(Object.keys(STATUS_LABELS) as BookingStatus[]).map((status) => [
            STATUS_LABELS[status],
            numbers.bookings[status],
          ])}
          empty="No bookings yet."
        />
      </div>
    </div>
  )
}

function Waiting({
  to,
  count,
  one,
  many,
}: {
  to: string
  count: number
  one: string
  many: string
}) {
  return (
    <Link
      to={to}
      className={`flex items-center justify-between gap-3 rounded-lg px-4 py-3.5 ${count > 0 ? 'bg-lavender font-semibold text-brand-dark hover:underline' : 'bg-neutral-100 text-neutral-600'}`}
    >
      {count === 0
        ? `No ${many} waiting`
        : count === 1
          ? `1 ${one} is waiting for you`
          : `${count} ${many} are waiting for you`}
      <ChevronRight className="size-5 shrink-0" aria-hidden />
    </Link>
  )
}

function Figure({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div>
      <dt className="text-sm text-neutral-600">{label}</dt>
      <dd className="mt-1">
        <span className="text-2xl font-bold">{value}</span>
        {note && <span className="block text-sm text-neutral-600">{note}</span>}
      </dd>
    </div>
  )
}

function ChartTitle({ children, subtitle }: { children: ReactNode; subtitle: string }) {
  return (
    <>
      <h2 className="text-xl font-bold">{children}</h2>
      <p className="text-sm text-neutral-600">{subtitle}</p>
    </>
  )
}

// The days are dates in Nepal already, so they must not be moved to another time zone.
const dayFormat = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'UTC',
  day: 'numeric',
  month: 'short',
})
const formatChartDay = (day: string) => dayFormat.format(new Date(day))
const bookingsText = (count: number) => (count === 1 ? '1 booking' : `${count} bookings`)

/** Requests on each day. Point at a day or tap it to read its number. */
function DayChart({ days }: { days: Analytics['days'] }) {
  const [pointed, setPointed] = useState<number>()
  const top = Math.max(...days.map(({ bookings }) => bookings))
  const total = days.reduce((sum, { bookings }) => sum + bookings, 0)
  const day = pointed === undefined ? undefined : days[pointed]
  return (
    <section>
      <ChartTitle subtitle="Requests on each of the last 30 days">
        Bookings requested
      </ChartTitle>
      <p className="mt-4 h-6 text-sm tabular-nums" aria-hidden>
        {day ? (
          <>
            <span className="font-semibold">{bookingsText(day.bookings)}</span> on{' '}
            {formatChartDay(day.day)}
          </>
        ) : (
          <>
            <span className="font-semibold">{bookingsText(total)}</span> in total
            {top > 0 && `, at most ${top} on one day`}
          </>
        )}
      </p>
      <div
        className="mt-2 flex h-40 border-b border-neutral-400"
        aria-hidden
        onPointerLeave={() => setPointed(undefined)}
      >
        {days.map(({ day, bookings }, index) => (
          <div
            key={day}
            onPointerEnter={() => setPointed(index)}
            onPointerDown={() => setPointed(index)}
            className={`flex h-full flex-1 items-end px-px ${pointed === index ? 'bg-lavender' : ''}`}
          >
            <div
              className="mx-auto w-full max-w-6 rounded-t bg-brand"
              style={{ height: top > 0 ? `${(bookings / top) * 100}%` : 0 }}
            />
          </div>
        ))}
      </div>
      <div className="mt-1.5 flex justify-between text-sm text-neutral-600" aria-hidden>
        <span>{formatChartDay(days[0]!.day)}</span>
        <span>Today</span>
      </div>
      <details className="mt-3">
        <summary className="cursor-pointer text-sm font-semibold text-brand">
          Show as a table
        </summary>
        <table className="mt-2 text-left text-sm tabular-nums">
          <thead className="text-neutral-600">
            <tr>
              <th scope="col" className="py-1 pr-10 font-semibold">
                Day
              </th>
              <th scope="col" className="py-1 font-semibold">
                Bookings
              </th>
            </tr>
          </thead>
          <tbody>
            {days.map(({ day, bookings }) => (
              <tr key={day}>
                <td className="py-0.5 pr-10">{formatChartDay(day)}</td>
                <td className="py-0.5">{bookings}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  )
}

/** A table whose numbers are also drawn as bars. */
function Bars({
  title,
  subtitle,
  rows,
  empty,
}: {
  title: string
  subtitle: string
  rows: [label: string, count: number][]
  empty: string
}) {
  const top = Math.max(0, ...rows.map(([, count]) => count))
  return (
    <section>
      <ChartTitle subtitle={subtitle}>{title}</ChartTitle>
      {top === 0 ? (
        <p className="mt-4 text-neutral-600">{empty}</p>
      ) : (
        <table className="mt-4 w-full text-left">
          <thead className="sr-only">
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Bookings</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, count]) => (
              <tr key={label}>
                <th scope="row" className="w-2/5 py-1.5 pr-4 font-normal break-words">
                  {label}
                </th>
                <td className="py-1.5">
                  <span className="flex items-center gap-2">
                    {count > 0 && (
                      <span
                        className="h-4 rounded-r bg-brand"
                        style={{ width: `${(count / top) * 85}%` }}
                        aria-hidden
                      />
                    )}
                    <span className="tabular-nums">{count}</span>
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
