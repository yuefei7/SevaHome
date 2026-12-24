import type { BookingDetail } from './bookings'
import { api } from './client'

export type ComplaintStatus = 'open' | 'resolved' | 'dismissed'

export interface Complaint {
  id: string
  description: string
  status: ComplaintStatus
  /** What the administrator wrote back. Empty while it is open. */
  answer: string
  created_at: string
  handled_at: string | null
}

export const sendComplaint = async (booking_id: string, description: string) =>
  (await api.post<BookingDetail>('/complaints', { booking_id, description })).data
