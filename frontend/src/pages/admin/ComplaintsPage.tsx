import { useCallback, useState } from 'react'
import { Link } from 'react-router'
import { type AdminComplaint, answerComplaint, listComplaints } from '../../api/admin'
import type { User } from '../../api/auth'
import type { ComplaintStatus } from '../../api/complaints'
import { toFormErrors } from '../../api/errors'
import {
  ErrorMessage,
  FilterButton,
  LoadError,
  Loading,
  Pager,
  secondaryButton,
  TextArea,
} from '../../components/ui'
import { formatDate, formatDay, formatPhone } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'
import { STATUS_LABELS } from '../bookings/StatusBadge'

const PAGE_SIZE = 20

const FILTERS: { status: ComplaintStatus; label: string; empty: string }[] = [
  { status: 'open', label: 'Waiting', empty: 'No complaints are waiting for an answer.' },
  { status: 'resolved', label: 'Resolved', empty: 'No complaints have been resolved yet.' },
  { status: 'dismissed', label: 'Dismissed', empty: 'No complaints have been dismissed.' },
]

export function ComplaintsPage() {
  const [filter, setFilter] = useState(FILTERS[0]!)
  const [offset, setOffset] = useState(0)
  const load = useCallback(
    () => listComplaints({ status: filter.status, limit: PAGE_SIZE, offset }),
    [filter, offset],
  )
  const { state, reload } = useLoad(load)

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Complaints</h1>
      <p className="mt-2 text-neutral-600">
        Problems that customers and workers reported from a booking. Only the person who reported it
        reads your answer.
      </p>
      <div className="mt-6 flex flex-wrap gap-2" role="group" aria-label="Filter by status">
        {FILTERS.map((option) => (
          <FilterButton
            key={option.status}
            active={option === filter}
            onClick={() => {
              setFilter(option)
              setOffset(0)
            }}
          >
            {option.label}
          </FilterButton>
        ))}
      </div>
      {state.status === 'loading' && <Loading />}
      {state.status === 'error' && <LoadError onRetry={reload} />}
      {state.status === 'done' && state.data.items.length === 0 && (
        <p className="py-16 text-center text-neutral-600">{filter.empty}</p>
      )}
      {state.status === 'done' && state.data.items.length > 0 && (
        <>
          <ul className="mt-6 divide-y divide-neutral-200 border-y border-neutral-200">
            {state.data.items.map((item) => (
              <Item
                key={item.id}
                item={item}
                // Answering the last one on a page would otherwise leave an empty page.
                onAnswered={() =>
                  state.data.items.length === 1 && offset > 0
                    ? setOffset(offset - PAGE_SIZE)
                    : reload()
                }
              />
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

const roleOf = (user: User) => (user.role === 'customer' ? 'customer' : 'worker')

function Person({ label, user }: { label: string; user: User }) {
  return (
    <div>
      <dt className="text-sm text-neutral-600">{label}</dt>
      <dd className="break-words">
        <Link
          to={`/admin/users?q=${encodeURIComponent(user.email)}`}
          className="font-semibold text-brand underline underline-offset-2"
        >
          {user.full_name}
        </Link>{' '}
        ({roleOf(user)}
        {!user.is_active && ', suspended'})
        <span className="block tabular-nums">{formatPhone(user.phone)}</span>
      </dd>
    </div>
  )
}

function Item({ item, onAnswered }: { item: AdminComplaint; onAnswered: () => void }) {
  const { booking } = item
  return (
    <li className="py-6">
      <h2 className="text-lg font-semibold">
        {booking.service}, {formatDay(booking.start)}
      </h2>
      <p className="text-neutral-600">
        Booking: {STATUS_LABELS[booking.status].toLowerCase()}. Reported{' '}
        {formatDate(item.created_at)}
      </p>
      <p className="mt-3 break-words whitespace-pre-line">{item.description}</p>
      <dl className="mt-4 grid gap-4 sm:grid-cols-2">
        <Person label="Reported by" user={item.raised_by} />
        <Person label="About" user={item.about} />
      </dl>
      {item.status === 'open' ? (
        <AnswerForm item={item} onAnswered={onAnswered} />
      ) : (
        <div className="mt-4 rounded-lg bg-lavender px-4 py-3">
          <p className="font-semibold">Answered {item.handled_at && formatDate(item.handled_at)}</p>
          <p className="break-words whitespace-pre-line">{item.answer}</p>
        </div>
      )}
    </li>
  )
}

function AnswerForm({ item, onAnswered }: { item: AdminComplaint; onAnswered: () => void }) {
  const [writing, setWriting] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()

  if (!writing) {
    return (
      <button
        type="button"
        className={`${secondaryButton} mt-4`}
        aria-label={`Answer ${item.raised_by.full_name}`}
        onClick={() => setWriting(true)}
      >
        Answer
      </button>
    )
  }

  async function send(status: 'resolved' | 'dismissed', answer: string) {
    setBusy(true)
    setError(undefined)
    try {
      await answerComplaint(item.id, status, answer)
      onAnswered()
    } catch (failure) {
      const { form, fields } = toFormErrors(failure)
      setError(form ?? fields.answer)
      setBusy(false)
    }
  }

  return (
    <form
      className="mt-5 space-y-4"
      onSubmit={(event) => {
        event.preventDefault()
        const { submitter } = event.nativeEvent as SubmitEvent
        const status = (submitter as HTMLButtonElement | null)?.value
        const answer = String(new FormData(event.currentTarget).get('answer'))
        void send(status === 'dismissed' ? 'dismissed' : 'resolved', answer)
      }}
    >
      <TextArea
        label={`Your answer to ${item.raised_by.full_name}`}
        name="answer"
        rows={3}
        autoFocus
        required
        minLength={5}
        maxLength={1000}
        hint="Resolve it if you did something about it. Dismiss it if nothing was needed."
      />
      {error && <ErrorMessage>{error}</ErrorMessage>}
      <div className="flex flex-wrap gap-3">
        <button
          type="submit"
          value="resolved"
          disabled={busy}
          className="rounded-lg bg-brand px-5 py-2.5 font-semibold text-white hover:bg-brand-dark disabled:opacity-70"
        >
          Send and resolve
        </button>
        <button type="submit" value="dismissed" disabled={busy} className={secondaryButton}>
          Send and dismiss
        </button>
        <button
          type="button"
          className={secondaryButton}
          disabled={busy}
          onClick={() => setWriting(false)}
        >
          Go back
        </button>
      </div>
    </form>
  )
}
