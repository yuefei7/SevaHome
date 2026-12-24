import { useState } from 'react'
import { useNavigate } from 'react-router'
import { type BookingDetail, getBooking } from '../../api/bookings'
import { toFormErrors } from '../../api/errors'
import { initiatePayment, type Payment, type PaymentMethod } from '../../api/payments'
import { ErrorMessage } from '../../components/ui'
import { formatDay, formatTime } from '../../lib/format'

const CHOICES: Record<PaymentMethod, { label: string; note: string }> = {
  cash: { label: 'Pay in cash', note: 'Give the money to the worker when the work is done.' },
  test: { label: 'Test payment', note: 'Try an online payment. No real money is taken.' },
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
  const name = method === 'cash' ? 'in cash' : 'with a test payment'
  if (status === 'refunded') return `Paid ${name}, then given back (${gateway_ref})`
  if (status !== 'paid' || !verified_at) return 'In cash, not received yet'
  const when = `${formatDay(verified_at)}, ${formatTime(verified_at)}`
  return `Paid ${name} on ${when}${gateway_ref ? ` (${gateway_ref})` : ''}`
}
