import { FlaskConical } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { type BookingDetail, getBooking } from '../../api/bookings'
import { nullIfMissing, toFormErrors } from '../../api/errors'
import { finishTestPayment } from '../../api/payments'
import { ErrorMessage, LoadError, Loading, secondaryButton } from '../../components/ui'
import { formatDay, formatRupees, formatTime } from '../../lib/format'
import { useLoad } from '../../lib/useLoad'

/** Stands in for the page of a payment company. It asks for no card or wallet details. */
export function TestPaymentPage() {
  const { id, paymentId } = useParams()
  const load = useCallback(() => nullIfMissing(getBooking(id!)), [id])
  const { state, reload } = useLoad(load)
  if (state.status === 'loading') return <Loading />
  if (state.status === 'error') return <LoadError onRetry={reload} />
  if (!state.data?.payment_methods.includes('test')) {
    return (
      <div className="mx-auto max-w-md px-4 py-20 text-center">
        <h1 className="text-3xl font-bold tracking-tight">This payment is not open</h1>
        <Link
          to={state.data ? `/customer/bookings/${state.data.id}` : '/customer/bookings'}
          className="mt-4 inline-block font-semibold text-brand underline underline-offset-2"
        >
          {state.data ? 'Go back to the booking' : 'See your bookings'}
        </Link>
      </div>
    )
  }
  return <Checkout booking={state.data} paymentId={paymentId!} />
}

function Checkout({ booking, paymentId }: { booking: BookingDetail; paymentId: string }) {
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const back = `/customer/bookings/${booking.id}`

  async function finish(succeed: boolean) {
    setBusy(true)
    setError(undefined)
    try {
      await finishTestPayment(paymentId, succeed)
      void navigate(back, { replace: true, state: { payment: succeed ? 'paid' : 'failed' } })
    } catch (failure) {
      setError(toFormErrors(failure).form ?? 'This payment is not open. Go back to the booking.')
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto w-full max-w-md px-4 py-12">
      <h1 className="text-3xl font-bold tracking-tight">Test payment</h1>
      <p className="mt-5 flex gap-2.5 rounded-lg bg-amber-100 px-4 py-3 text-amber-900">
        <FlaskConical className="mt-0.5 size-5 shrink-0" aria-hidden />
        <span>This is a pretend payment for trying out the site. No real money is taken.</span>
      </p>
      <p className="mt-8 text-4xl font-bold tabular-nums">{formatRupees(booking.price_paisa)}</p>
      <p className="mt-2 break-words">
        {booking.category.name} with {booking.provider_name}
      </p>
      <p className="text-neutral-600">
        {formatDay(booking.start)}, {formatTime(booking.start)}
      </p>
      {error && (
        <div className="mt-6">
          <ErrorMessage>{error}</ErrorMessage>
        </div>
      )}
      <div className="mt-8 space-y-3">
        <button
          type="button"
          disabled={busy}
          onClick={() => void finish(true)}
          className="w-full rounded-lg bg-brand px-5 py-3 font-semibold text-white hover:bg-brand-dark disabled:opacity-70"
        >
          Pay {formatRupees(booking.price_paisa)}
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void finish(false)}
          className={`${secondaryButton} w-full py-3`}
        >
          Make the payment fail
        </button>
      </div>
      <Link
        to={back}
        className="mt-6 inline-block font-semibold text-brand underline underline-offset-2"
      >
        Go back without paying
      </Link>
    </div>
  )
}
