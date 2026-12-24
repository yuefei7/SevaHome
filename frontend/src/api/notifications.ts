import type { Role } from './auth'
import { api } from './client'

type BookingNotificationType =
  | 'booking_requested'
  | 'booking_accepted'
  | 'booking_rejected'
  | 'booking_confirmed'
  | 'booking_started'
  | 'booking_completed'
  | 'booking_cancelled'
  | 'work_confirmed'
  | 'payment_received'
  | 'review_received'
  | 'complaint_answered'

interface BookingPayload {
  booking_id: string
  service: string
  start: string
  other_name: string
  /** Null if it happened automatically. */
  by: Role | null
}

/** What happened, without the times that only a saved notification has. */
export type Notice = { id: string } & (
  | { type: BookingNotificationType; payload: BookingPayload }
  | { type: 'id_approved'; payload: object }
  | { type: 'id_rejected'; payload: object }
)

export type Notification = Notice & { read_at: string | null; created_at: string }

export const listNotifications = async (params: { limit: number; offset: number }) =>
  (await api.get<{ items: Notification[]; total: number }>('/notifications', { params })).data
export const getUnread = async () =>
  (await api.get<{ messages: number; notifications: number }>('/notifications/unread')).data
export const readNotification = (id: string) => api.post(`/notifications/${id}/read`)
export const readAllNotifications = (booking_id?: string) =>
  api.post('/notifications/read-all', null, { params: { booking_id } })
