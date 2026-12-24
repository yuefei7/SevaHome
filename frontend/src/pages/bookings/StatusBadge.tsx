import type { BookingStatus } from '../../api/bookings'

export const STATUS_LABELS: Record<BookingStatus, string> = {
  pending: 'Waiting for an answer',
  accepted: 'Accepted',
  rejected: 'Declined',
  confirmed: 'Confirmed',
  in_progress: 'In progress',
  completed: 'Finished',
  cancelled: 'Cancelled',
}

const COLORS: Record<BookingStatus, string> = {
  pending: 'bg-amber-100 text-amber-900',
  accepted: 'bg-lavender text-brand-dark',
  rejected: 'bg-neutral-200 text-neutral-800',
  confirmed: 'bg-green-100 text-green-900',
  in_progress: 'bg-green-100 text-green-900',
  completed: 'bg-neutral-200 text-neutral-800',
  cancelled: 'bg-neutral-200 text-neutral-800',
}

export function StatusBadge({ status }: { status: BookingStatus }) {
  return (
    <span
      className={`inline-block shrink-0 rounded-md px-2.5 py-1 text-sm font-semibold ${COLORS[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  )
}
