import { BadgeCheck, MapPin } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { nullIfMissing } from '../../api/errors'
import { listReviews } from '../../api/reviews'
import { getWorker, type Worker } from '../../api/workers'
import { useAuth } from '../../auth/AuthContext'
import { Avatar } from '../../components/Avatar'
import { RatingSummary, Stars } from '../../components/Stars'
import { LoadError, Loading, Pager } from '../../components/ui'
import {
  formatClock,
  formatDate,
  formatExperience,
  formatRupees,
  WEEK_ORDER,
  WEEKDAYS,
} from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

const searchLink = 'font-semibold text-brand underline underline-offset-2'

export function WorkerPage() {
  const { id } = useParams()
  const load = useCallback(() => nullIfMissing(getWorker(id!)), [id])
  const { state, reload } = useLoad(load)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  if (!state.data) {
    return (
      <div className="mx-auto max-w-md px-4 py-20 text-center">
        <h1 className="text-3xl font-bold tracking-tight">Worker not found</h1>
        <p className="mt-2 text-neutral-600">They may no longer be taking work.</p>
        <Link to="/workers" className={`${searchLink} mt-4 inline-block`}>
          See other workers
        </Link>
      </div>
    )
  }
  return <Profile worker={state.data} />
}

function Profile({ worker }: { worker: Worker }) {
  const { user } = useAuth()
  const [params] = useSearchParams()
  const date = params.get('date')
  // Visitors see the links too, and log in on the way.
  const canBook = (!user || user.role === 'customer') && worker.availability.length > 0
  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-12 sm:px-6">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
        <Avatar name={worker.full_name} photoUrl={worker.photo_url} size="large" />
        <div className="min-w-0">
          <h1 className="text-3xl font-bold tracking-tight break-words">{worker.full_name}</h1>
          <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-neutral-600">
            <span className="flex items-center gap-1.5">
              <MapPin className="size-4.5" aria-hidden />
              {worker.district}
            </span>
            <span className="flex items-center gap-1.5">
              <BadgeCheck className="size-4.5 text-brand" aria-hidden />
              ID checked
            </span>
            <span>{formatExperience(worker.years_experience)}</span>
            <RatingSummary average={worker.rating_avg} count={worker.rating_count} />
          </div>
        </div>
      </div>

      {worker.bio && (
        <section className="mt-10">
          <h2 className="text-xl font-bold">About</h2>
          <p className="mt-2 break-words whitespace-pre-line">{worker.bio}</p>
        </section>
      )}

      <section className="mt-10">
        <h2 className="text-xl font-bold">Services and prices</h2>
        <ul className="mt-3 divide-y divide-neutral-200 border-y border-neutral-200">
          {worker.services.map(({ category, hourly_rate_paisa }) => (
            <li key={category.id} className="flex items-center justify-between gap-6 py-4">
              <div>
                <p className="font-semibold">{category.name}</p>
                <p className="text-sm text-neutral-600">{category.description}</p>
              </div>
              <div className="flex shrink-0 flex-col items-end gap-2 sm:flex-row sm:items-center sm:gap-5">
                <p>
                  <span className="font-bold">{formatRupees(hourly_rate_paisa)}</span> an hour
                </p>
                {canBook && (
                  <Link
                    to={`/workers/${worker.id}/book?${new URLSearchParams({
                      service: category.slug,
                      ...(date && { date }),
                    })}`}
                    aria-label={`Book ${category.name}`}
                    className="rounded-lg bg-brand px-5 py-2 font-semibold text-white hover:bg-brand-dark"
                  >
                    Book
                  </Link>
                )}
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="mt-10">
        <h2 className="text-xl font-bold">Working hours</h2>
        {worker.availability.length === 0 ? (
          <p className="mt-2 text-neutral-600">
            {worker.full_name} has not set working hours yet, so they cannot be booked.
          </p>
        ) : (
          <WorkingHours worker={worker} />
        )}
      </section>

      {worker.rating_count > 0 && <Reviews workerId={worker.id} />}
    </div>
  )
}

function WorkingHours({ worker }: { worker: Worker }) {
  const days = new Map(worker.availability.map((day) => [day.weekday, day]))
  return (
    <dl className="mt-3 grid max-w-sm grid-cols-[auto_1fr] gap-x-8 gap-y-1.5">
      {WEEK_ORDER.map((weekday) => {
        const day = days.get(weekday)
        return (
          <div key={weekday} className="contents">
            <dt>{WEEKDAYS[weekday]}</dt>
            <dd className={day ? '' : 'text-neutral-600'}>
              {day
                ? `${formatClock(parseInt(day.start_time))} to ${formatClock(parseInt(day.end_time))}`
                : 'Day off'}
            </dd>
          </div>
        )
      })}
    </dl>
  )
}

const REVIEWS_SHOWN = 5

function Reviews({ workerId }: { workerId: string }) {
  const [offset, setOffset] = useState(0)
  const load = useCallback(
    () => listReviews(workerId, { limit: REVIEWS_SHOWN, offset }),
    [workerId, offset],
  )
  const { state, reload } = useLoad(load)
  return (
    <section className="mt-10">
      <h2 className="text-xl font-bold">Reviews</h2>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && (
        <>
          <ul className="mt-3 divide-y divide-neutral-200 border-y border-neutral-200">
            {state.data.items.map((review) => (
              <li key={review.id} className="py-4">
                <Stars rating={review.rating} />
                {review.comment && (
                  <p className="mt-1.5 break-words whitespace-pre-line">{review.comment}</p>
                )}
                <p className="mt-1.5 text-sm text-neutral-600">
                  {review.first_name}, {review.service}, {formatDate(review.created_at)}
                </p>
              </li>
            ))}
          </ul>
          <Pager
            offset={offset}
            pageSize={REVIEWS_SHOWN}
            shown={state.data.items.length}
            total={state.data.total}
            onChange={setOffset}
          />
        </>
      )}
    </section>
  )
}
