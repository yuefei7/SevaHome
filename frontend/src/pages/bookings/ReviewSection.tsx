import type { BookingDetail } from '../../api/bookings'
import { sendReview } from '../../api/reviews'
import { StarPicker, Stars } from '../../components/Stars'
import { ErrorMessage, SubmitButton, TextArea } from '../../components/ui'
import { useForm } from '../../lib/useForm'

/** The form for a review, or the review once it is there. */
export function ReviewSection({
  booking,
  onChange,
}: {
  booking: BookingDetail
  onChange: (booking: BookingDetail) => void
}) {
  const { errors, busy, onSubmit } = useForm(async (values) => {
    onChange(
      await sendReview(booking.id, { rating: Number(values.rating), comment: values.comment! }),
    )
  })

  if (booking.review) {
    const { rating, comment, is_hidden } = booking.review
    return (
      <section className="mt-10">
        <h2 className="mb-2 text-xl font-bold">Review</h2>
        <Stars rating={rating} />
        {comment && <p className="mt-2 break-words whitespace-pre-line">{comment}</p>}
        {is_hidden && (
          <p className="mt-2 text-neutral-600">
            An administrator has hidden this review, so other people cannot see it.
          </p>
        )}
      </section>
    )
  }
  if (!booking.can_review) return null
  return (
    <section className="mt-10">
      <h2 className="text-xl font-bold break-words">How was {booking.provider_name}?</h2>
      <form onSubmit={onSubmit} className="mt-4 space-y-5">
        {errors.form && <ErrorMessage>{errors.form}</ErrorMessage>}
        <StarPicker name="rating" label="Your rating" />
        <TextArea
          label="Your review (optional)"
          name="comment"
          rows={4}
          maxLength={1000}
          hint="Everyone can read this, with your first name. It cannot be changed later."
          error={errors.fields.comment}
        />
        <div className="sm:w-48">
          <SubmitButton busy={busy}>Send review</SubmitButton>
        </div>
      </form>
    </section>
  )
}
