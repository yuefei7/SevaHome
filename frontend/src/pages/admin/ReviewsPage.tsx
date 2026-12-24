import { useCallback, useState } from 'react'
import { type AdminReview, hideReview, listAllReviews } from '../../api/admin'
import { Stars } from '../../components/Stars'
import {
  ErrorMessage,
  FilterButton,
  LoadError,
  Loading,
  Pager,
  secondaryButton,
} from '../../components/ui'
import { formatDate } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

const PAGE_SIZE = 20

export function ReviewsPage() {
  const [onlyHidden, setOnlyHidden] = useState(false)
  const [offset, setOffset] = useState(0)
  const load = useCallback(
    () => listAllReviews({ hidden: onlyHidden || undefined, limit: PAGE_SIZE, offset }),
    [onlyHidden, offset],
  )
  const { state, reload, refresh } = useLoad(load)

  function filter(hidden: boolean) {
    setOnlyHidden(hidden)
    setOffset(0)
  }

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Reviews</h1>
      <p className="mt-2 text-neutral-600">
        A hidden review leaves the worker’s page and no longer counts in their rating.
      </p>
      <div className="mt-6 flex gap-2" role="group" aria-label="Filter reviews">
        <FilterButton active={!onlyHidden} onClick={() => filter(false)}>
          All
        </FilterButton>
        <FilterButton active={onlyHidden} onClick={() => filter(true)}>
          Hidden
        </FilterButton>
      </div>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <p className="py-16 text-center text-neutral-600">
          {onlyHidden ? 'No hidden reviews.' : 'No reviews yet.'}
        </p>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
        <>
          <ul className="mt-6 divide-y divide-neutral-200 border-y border-neutral-200">
            {state.data.items.map((review) => (
              <Row key={review.id} review={review} onChanged={refresh} />
            ))}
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

function Row({ review, onChanged }: { review: AdminReview; onChanged: () => void }) {
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)

  async function toggle() {
    setBusy(true)
    setFailed(false)
    try {
      await hideReview(review.id, !review.is_hidden)
      onChanged()
    } catch {
      setFailed(true)
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className="py-5">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-60 flex-1">
          <h2 className="font-semibold break-words">
            {review.customer_name} about {review.provider_name}
            {review.is_hidden && (
              <span className="ml-2 font-normal text-neutral-600">(hidden)</span>
            )}
          </h2>
          <div className="mt-1 flex flex-wrap items-center gap-x-3 text-neutral-600">
            <Stars rating={review.rating} />
            {review.service}, {formatDate(review.created_at)}
          </div>
          {review.comment && (
            <p className="mt-2 break-words whitespace-pre-line">{review.comment}</p>
          )}
        </div>
        <button
          type="button"
          className={secondaryButton}
          disabled={busy}
          aria-label={`${review.is_hidden ? 'Show' : 'Hide'} the review by ${review.customer_name}`}
          onClick={() => void toggle()}
        >
          {review.is_hidden ? 'Show' : 'Hide'}
        </button>
      </div>
      {failed && (
        <div className="mt-3">
          <ErrorMessage>The review could not be changed. Try again.</ErrorMessage>
        </div>
      )}
    </li>
  )
}
