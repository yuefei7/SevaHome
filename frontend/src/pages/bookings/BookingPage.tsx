import { MessageCircle } from 'lucide-react'
import { type ReactNode, useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import {
  actOnBooking,
  type BookingAction,
  type BookingDetail,
  getBooking,
} from '../../api/bookings'
import { nullIfMissing, toFormErrors } from '../../api/errors'
import { readAllNotifications } from '../../api/notifications'
import { useAuth } from '../../auth/AuthContext'
import {
  ErrorMessage,
  LoadError,
  Loading,
  secondaryButton,
  SuccessMessage,
  TextArea,
} from '../../components/ui'
import {
  formatAddress,
  formatDay,
  formatHours,
  formatPhone,
  formatRupees,
  formatTime,
} from '../../lib/format'
import { useLoad } from '../../lib/useLoad'
import { useVisible } from '../../lib/useVisible'
import { useLiveEvents } from '../../live/LiveContext'
import { ComplaintSection } from './ComplaintSection'
import { PaymentChoice, paymentText } from './Payment'
import { ReviewSection } from './ReviewSection'
import { STATUS_LABELS, StatusBadge } from './StatusBadge'

export function BookingPage() {
  const { id } = useParams()
  const load = useCallback(() => nullIfMissing(getBooking(id!)), [id])
  const { state, reload, refresh, replace } = useLoad(load)
  useLiveEvents((event) => {
    if (
      event.type === 'connected' ||
      (event.type === 'booking.status_changed' && event.booking_id === id) ||
      // Such as the answer to a report, which only its sender hears of.
      (event.type === 'notification.new' &&
        'booking_id' in event.notification.payload &&
        event.notification.payload.booking_id === id)
    ) {
      refresh()
    }
  })
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  if (!state.data) {
    return (
      <div className="mx-auto max-w-md px-4 py-20 text-center">
        <h1 className="text-3xl font-bold tracking-tight">Booking not found</h1>
        <Link
          to=".."
          relative="path"
          className="mt-4 inline-block font-semibold text-brand underline underline-offset-2"
        >
          See your bookings
        </Link>
      </div>
    )
  }
  return <Details booking={state.data} onChange={replace} />
}

/** What happens next, in the words of the person reading it. */
function nextStep(booking: BookingDetail, isCustomer: boolean): string {
  const worker = booking.provider_name
  const customer = booking.customer_name
  const paid = booking.payment?.status === 'paid'
  switch (booking.status) {
    case 'pending':
      return isCustomer
        ? `${worker} has 24 hours to answer. Until then, nobody else can book this time.`
        : 'Answer within 24 hours, or the request is cancelled. You see the full address and phone number once you accept.'
    case 'accepted':
      return isCustomer
        ? `${worker} said yes. Choose how to pay to make the booking final.`
        : `Waiting for ${customer} to choose how to pay. The booking is final after that.`
    case 'confirmed':
      return isCustomer
        ? `${worker} will come at the time below. ${paid ? 'You have already paid.' : 'Pay in cash when the work is done.'}`
        : `You can start the job from 30 minutes before its time. ${paid ? `${customer} has already paid.` : 'The customer pays you in cash.'}`
    case 'in_progress':
      return isCustomer ? `${worker} is working.` : 'Mark the job as finished when you are done.'
    case 'completed':
      if (booking.customer_confirmed_at) {
        return `${isCustomer ? 'You' : customer} confirmed that the work was done.`
      }
      return isCustomer
        ? `${worker} marked the job as finished. Confirm it if the work was done.`
        : `Waiting for ${customer} to confirm the work.`
    case 'rejected':
      return isCustomer
        ? 'The worker cannot take this job. You can book someone else.'
        : 'You declined this request.'
    case 'cancelled':
      return 'This booking will not take place.'
  }
}

const BUTTONS: Record<BookingAction, string> = {
  accept: 'Accept',
  reject: 'Decline',
  start: 'Start job',
  complete: 'Mark as finished',
  'cash-received': 'I received the cash',
  confirm: 'Confirm the work is done',
  cancel: 'Cancel booking',
}

const PEOPLE = { customer: 'customer', provider: 'worker', admin: 'administrator' }

function Details({
  booking,
  onChange,
}: {
  booking: BookingDetail
  onChange: (booking: BookingDetail) => void
}) {
  const isCustomer = useAuth().user?.role === 'customer'
  const location = useLocation()
  const arrived = location.state as { justSent?: boolean; payment?: 'paid' | 'failed' | 'refunded' } | null
  const visible = useVisible()

  // This page shows what the notifications about the booking say, so they are read.
  useEffect(() => {
    if (visible) readAllNotifications(booking.id).catch(() => {})
  }, [visible, booking])

  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-12">
      <Link
        to=".."
        relative="path"
        className="font-semibold text-brand underline underline-offset-2"
      >
        All bookings
      </Link>
      <h1 className="mt-4 text-3xl font-bold tracking-tight break-words">
        {booking.category.name}{' '}
        {isCustomer ? `with ${booking.provider_name}` : `for ${booking.customer_name}`}
      </h1>
      {arrived?.justSent && booking.status === 'pending' && (
        <div className="mt-6">
          <SuccessMessage>Request sent</SuccessMessage>
        </div>
      )}
      {arrived?.payment === 'paid' && booking.status === 'confirmed' && (
        <div className="mt-6">
          <SuccessMessage>Payment received. Your booking is confirmed</SuccessMessage>
        </div>
      )}
      {arrived?.payment === 'failed' && booking.payment_methods.length > 0 && (
        <div className="mt-6">
          <ErrorMessage>The payment did not go through. Try again or pay in cash.</ErrorMessage>
        </div>
      )}
      {arrived?.payment === 'refunded' && (
        <div className="mt-6">
          <ErrorMessage>
            eSewa received your payment after this booking was closed or paid another way, so it is
            marked as given back.
          </ErrorMessage>
        </div>
      )}
      <div className="mt-5">
        <StatusBadge status={booking.status} />
        <p className="mt-3">{nextStep(booking, isCustomer)}</p>
      </div>
      {booking.payment_methods.length > 0 && (
        <PaymentChoice booking={booking} onChange={onChange} />
      )}
      <Actions booking={booking} isCustomer={isCustomer} onChange={onChange} />
      <Link
        to={`../../messages/${booking.conversation_id}`}
        relative="path"
        className="mt-6 inline-flex items-center gap-2 font-semibold text-brand underline underline-offset-2"
      >
        <MessageCircle className="size-5" aria-hidden />
        {isCustomer ? 'Message the worker' : 'Message the customer'}
      </Link>

      <dl className="mt-10 divide-y divide-neutral-200 border-y border-neutral-200">
        <Fact label="Date">{formatDay(booking.start)}</Fact>
        <Fact label="Time">
          {formatTime(booking.start)} to {formatTime(booking.end)} ({formatHours(booking.hours)})
        </Fact>
        <Fact label="Price">{formatRupees(booking.price_paisa)}</Fact>
        {booking.payment && <Fact label="Payment">{paymentText(booking.payment)}</Fact>}
        {booking.commission_paisa !== null && (
          <Fact label="Commission">
            {booking.commission_paisa === 0
              ? 'Free for this job'
              : `${formatRupees(booking.commission_paisa)} to Sewa Home. You keep ${formatRupees(booking.price_paisa - booking.commission_paisa)}.`}
          </Fact>
        )}
        <Fact label="Address">
          {booking.address ? formatAddress(booking.address) : booking.district}
        </Fact>
        {booking.other_phone && (
          <Fact label="Phone">
            <a
              href={`tel:${booking.other_phone}`}
              className="font-semibold text-brand underline underline-offset-2"
            >
              {formatPhone(booking.other_phone)}
            </a>
          </Fact>
        )}
        {booking.care_notes && <Fact label="Care details">{booking.care_notes}</Fact>}
      </dl>

      <ReviewSection booking={booking} onChange={onChange} />

      <section className="mt-10">
        <h2 className="text-xl font-bold">History</h2>
        <ol className="mt-3 space-y-3">
          {booking.history.map(({ status, at, by, reason }) => (
            <li key={status}>
              <span className="font-semibold">
                {status === 'pending' ? 'Requested' : STATUS_LABELS[status]}
              </span>{' '}
              <span className="text-neutral-600">
                {by ? `by the ${PEOPLE[by]}` : 'automatically'}, {formatDay(at)}, {formatTime(at)}
              </span>
              {reason && <p className="break-words whitespace-pre-line">{reason}</p>}
            </li>
          ))}
        </ol>
      </section>

      <ComplaintSection booking={booking} onChange={onChange} />
    </div>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="gap-6 py-3 sm:flex">
      <dt className="w-32 shrink-0 text-neutral-600">{label}</dt>
      <dd className="min-w-0 break-words whitespace-pre-line">{children}</dd>
    </div>
  )
}

function Actions({
  booking,
  isCustomer,
  onChange,
}: {
  booking: BookingDetail
  isCustomer: boolean
  onChange: (booking: BookingDetail) => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  // Declining and cancelling ask for a reason first.
  const [stopping, setStopping] = useState<'reject' | 'cancel'>()

  async function act(action: BookingAction, reason?: string) {
    setBusy(true)
    setError(undefined)
    try {
      onChange(await actOnBooking(booking.id, action, reason))
      setStopping(undefined)
    } catch (failure) {
      const { form, fields } = toFormErrors(failure)
      setError(form ?? fields.reason)
    } finally {
      setBusy(false)
    }
  }

  if (stopping && booking.actions.includes(stopping)) {
    const needsReason = stopping === 'cancel' && !isCustomer
    return (
      <form
        className="mt-6 space-y-4"
        onSubmit={(event) => {
          event.preventDefault()
          void act(stopping, String(new FormData(event.currentTarget).get('reason')))
        }}
      >
        <TextArea
          label={needsReason ? 'Reason' : 'Reason (optional)'}
          name="reason"
          rows={3}
          autoFocus
          required={needsReason}
          minLength={needsReason ? 5 : undefined}
          maxLength={500}
          hint={isCustomer ? 'The worker can read this.' : 'The customer can read this.'}
        />
        {error && <ErrorMessage>{error}</ErrorMessage>}
        <div className="flex flex-wrap gap-3">
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-red-700 px-5 py-2.5 font-semibold text-white hover:bg-red-800 disabled:opacity-70"
          >
            {BUTTONS[stopping]}
          </button>
          <button
            type="button"
            className={secondaryButton}
            onClick={() => {
              setStopping(undefined)
              setError(undefined)
            }}
          >
            Go back
          </button>
        </div>
      </form>
    )
  }

  return (
    <>
      {error && (
        <div className="mt-6">
          <ErrorMessage>{error}</ErrorMessage>
        </div>
      )}
      {booking.actions.length > 0 && (
        <div className="mt-6 flex flex-wrap gap-3">
          {booking.actions.map((action) =>
            action === 'reject' || action === 'cancel' ? (
              <button
                key={action}
                type="button"
                disabled={busy}
                className={secondaryButton}
                onClick={() => {
                  setError(undefined)
                  setStopping(action)
                }}
              >
                {BUTTONS[action]}
              </button>
            ) : (
              <button
                key={action}
                type="button"
                disabled={busy}
                onClick={() => void act(action)}
                className="rounded-lg bg-brand px-5 py-2.5 font-semibold text-white hover:bg-brand-dark disabled:opacity-70"
              >
                {BUTTONS[action]}
              </button>
            ),
          )}
        </div>
      )}
    </>
  )
}
