import type { Role } from '../api/auth'
import type { Notice } from '../api/notifications'
import { formatDay, formatTime } from './format'

/** What a notification says to the person who gets it. */
export function noticeText(notice: Notice): string {
  if (notice.type === 'id_approved') return 'Your ID has been checked and you are verified.'
  if (notice.type === 'id_rejected') {
    return 'Your ID was not accepted. See why and send another document.'
  }

  const { service, other_name, start, by } = notice.payload
  const when = `${formatDay(start)}, ${formatTime(start)}`
  switch (notice.type) {
    case 'booking_requested':
      return `${other_name} asks for ${service} on ${when}.`
    case 'booking_accepted':
      return `${other_name} accepted your ${service} booking for ${when}. Choose how to pay to make it final.`
    case 'booking_rejected':
      return `${other_name} cannot take your ${service} booking for ${when}.`
    case 'booking_confirmed':
      return `${other_name} confirmed the ${service} booking for ${when}.`
    case 'booking_started':
      return `${other_name} started the ${service} job.`
    case 'booking_completed':
      return `${other_name} finished the ${service} job. Confirm it if the work was done.`
    case 'booking_cancelled':
      if (by === 'admin') {
        return `Sewa Home cancelled the ${service} booking with ${other_name} for ${when}.`
      }
      return by
        ? `${other_name} cancelled the ${service} booking for ${when}.`
        : `The ${service} booking with ${other_name} for ${when} was cancelled automatically.`
    case 'work_confirmed':
      return `${other_name} confirmed that the ${service} job was done.`
    case 'payment_received':
      return `${other_name} received your cash for the ${service} job.`
    case 'review_received':
      return `${other_name} reviewed your ${service} job.`
    case 'complaint_answered':
      return `Sewa Home answered your report about the ${service} booking on ${when}.`
  }
}

/** The page that a notification is about. */
export const noticeLink = (notice: Notice, role: Role) =>
  notice.type === 'id_approved' || notice.type === 'id_rejected'
    ? '/provider/verification'
    : `/${role}/bookings/${notice.payload.booking_id}`
