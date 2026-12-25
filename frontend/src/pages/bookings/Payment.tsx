import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { type BookingDetail, getBooking } from '../../api/bookings'
import { toFormErrors } from '../../api/errors'
import {
  initiatePayment,
  type Payment,
  type PaymentMethod,
  type PaymentStarted,
} from '../../api/payments'
import { ErrorMessage } from '../../components/ui'
import { formatDay, formatTime } from '../../lib/format'

const CHOICES: Record<PaymentMethod, { label: string; note: string }> = {
  cash: { label: 'Pay in cash', note: 'Give the money to the worker when the work is done.' },
  esewa: { label: 'Pay with eSewa', note: 'Opens eSewa’s test site. No real money is taken.' },
  test: { label: 'Test payment', note: 'Try an online payment. No real money is taken.' },
}

/** Go to eSewa's page. It accepts only a posted form, so a link would not do. */
function leaveWith({ url, fields }: NonNullable<PaymentStarted['form']>) {
  const form = document.createElement('form')
  form.method = 'post'
  form.action = url
  for (const [name, value] of Object.entries(fields)) {
    const input = document.createElement('input')
    input.type = 'hidden'
    input.name = name
    input.value = value
    form.append(input)
  }
  document.body.append(form)
  form.submit()
  form.remove()
}

/** The customer's choice of how to pay. Cash makes the booking final at once. */
export function PaymentChoice({
  booking,
  onChange,
}: {
  booking: BookingDetail
  onChange: (booking: BookingDetail) => void
}) {
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()

  async function choose(method: PaymentMethod) {
    setBusy(true)
    setError(undefined)
    try {
      const payment = await initiatePayment(booking.id, method)
      if (payment.form) {
        leaveWith(payment.form)
        return
      }
      if (method === 'test') {
        void navigate(`/customer/bookings/${booking.id}/pay/${payment.id}`)
        return
      }
      onChange(await getBooking(booking.id))
    } catch (failure) {
      setError(toFormErrors(failure).form)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="mt-6" aria-label="How to pay">
      {error && (
        <div className="mb-4">
          <ErrorMessage>{error}</ErrorMessage>
        </div>
      )}
      {booking.unfinished_payment && (
        <p className="mb-4 rounded-lg bg-amber-100 px-4 py-3 text-amber-900">
          You started an eSewa payment. If you finished it,{' '}
          <Link
            to={`/customer/bookings/${booking.id}/esewa/${booking.unfinished_payment.id}`}
            className="font-semibold underline underline-offset-2"
          >
            check whether it arrived
          </Link>
          . If not, choose how to pay below.
        </p>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        {booking.payment_methods.map((method) => (
          <button
            key={method}
            type="button"
            disabled={busy}
            onClick={() => void choose(method)}
            className="rounded-lg border border-neutral-400 px-4 py-3.5 text-left hover:border-brand hover:bg-lavender disabled:opacity-70"
          >
            <span className="block font-semibold text-brand">{CHOICES[method].label}</span>
            <span className="block text-sm text-neutral-600">{CHOICES[method].note}</span>
          </button>
        ))}
      </div>
    </section>
  )
}

/** Where the money for a booking is, in a few words. */
export function paymentText({ method, status, verified_at, gateway_ref }: Payment): string {
  const name = { cash: 'in cash', esewa: 'with eSewa', test: 'with a test payment' }[method]
  if (status === 'refunded') return `Paid ${name}, then given back (${gateway_ref})`
  if (status !== 'paid' || !verified_at) return 'In cash, not received yet'
  const when = `${formatDay(verified_at)}, ${formatTime(verified_at)}`
  return `Paid ${name} on ${when}${gateway_ref ? ` (${gateway_ref})` : ''}`
}
