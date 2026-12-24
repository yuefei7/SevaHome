import { useState } from 'react'
import type { BookingDetail } from '../../api/bookings'
import { sendComplaint } from '../../api/complaints'
import { ErrorMessage, secondaryButton, SubmitButton, TextArea } from '../../components/ui'
import { formatDate } from '../../lib/format'
import { useForm } from '../../lib/useForm'

/** Report a problem to the administrators, and read what they answered. */
export function ComplaintSection({
  booking,
  onChange,
}: {
  booking: BookingDetail
  onChange: (booking: BookingDetail) => void
}) {
  const [writing, setWriting] = useState(false)
  const { errors, busy, onSubmit } = useForm(async (values) => {
    onChange(await sendComplaint(booking.id, values.description!))
    setWriting(false)
  })

  return (
    <section className="mt-10">
      <h2 className="text-xl font-bold">Problem with this booking?</h2>
      {booking.complaints.length > 0 && (
        <ul className="mt-4 space-y-5">
          {booking.complaints.map((complaint) => (
            <li key={complaint.id}>
              <p className="text-neutral-600">You reported on {formatDate(complaint.created_at)}</p>
              <p className="break-words whitespace-pre-line">{complaint.description}</p>
              {complaint.handled_at ? (
                <div className="mt-2 rounded-lg bg-lavender px-4 py-3">
                  <p className="font-semibold">
                    Sewa Home answered on {formatDate(complaint.handled_at)}
                  </p>
                  <p className="break-words whitespace-pre-line">{complaint.answer}</p>
                </div>
              ) : (
                <p className="mt-1 font-semibold">Sewa Home is looking into it.</p>
              )}
            </li>
          ))}
        </ul>
      )}
      {booking.can_complain &&
        (writing ? (
          <form onSubmit={onSubmit} className="mt-4 space-y-5">
            {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
            <TextArea
              label="What happened?"
              name="description"
              rows={4}
              autoFocus
              required
              minLength={10}
              maxLength={1000}
              hint="Only Sewa Home reads this. The other person is not told."
              error={errors.fields.description}
            />
            <div className="flex flex-wrap gap-3">
              <div>
                <SubmitButton busy={busy}>Send report</SubmitButton>
              </div>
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
        ) : (
          <button
            type="button"
            className={`${secondaryButton} mt-4`}
            onClick={() => setWriting(true)}
          >
            {booking.complaints.length > 0 ? 'Report another problem' : 'Report a problem'}
          </button>
        ))}
    </section>
  )
}
