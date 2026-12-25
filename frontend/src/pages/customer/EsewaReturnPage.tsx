import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { toFormErrors } from '../../api/errors'
import { checkEsewaPayment } from '../../api/payments'
import { Loading, secondaryButton } from '../../components/ui'

/** Where eSewa sends the customer back to, whether or not they paid. The address says
 *  nothing that can be trusted, so the server asks eSewa for the result. */
export function EsewaReturnPage() {
  const { id, paymentId } = useParams()
  const navigate = useNavigate()
  const [message, setMessage] = useState<string>()
  const back = `/customer/bookings/${id}`

  const check = useCallback(async () => {
    setMessage(undefined)
    try {
      const { status } = await checkEsewaPayment(paymentId!)
      if (status === 'pending' || status === 'cancelled') {
        setMessage(
          'eSewa has not received this payment yet. If you have paid, wait a moment and check again. If not, go back and choose how to pay.',
        )
        return
      }
      void navigate(back, { replace: true, state: { payment: status } })
    } catch (failure) {
      const { form } = toFormErrors(failure)
      setMessage(form ?? 'This payment was not found. Go back to the booking.')
    }
  }, [paymentId, back, navigate])

  useEffect(() => {
    void check()
  }, [check])

  if (!message) return <Loading label="Checking your payment with eSewa" />
  return (
    <div className="mx-auto max-w-md px-4 py-20 text-center">
      <h1 className="text-3xl font-bold tracking-tight">Payment not confirmed</h1>
      <p role="alert" className="mt-3">
        {message}
      </p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <button
          type="button"
          onClick={() => void check()}
          className="rounded-lg bg-brand px-5 py-2.5 font-semibold text-white hover:bg-brand-dark"
        >
          Check again
        </button>
        <Link to={back} className={secondaryButton}>
          Go back to the booking
        </Link>
      </div>
    </div>
  )
}
