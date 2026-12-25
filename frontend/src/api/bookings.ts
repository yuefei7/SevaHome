import type { Address } from './addresses'
import type { District, Role } from './auth'
import { api } from './client'
import type { Complaint } from './complaints'
import type { Payment, PaymentMethod } from './payments'
import type { Review } from './reviews'
import type { Category } from './services'

export type BookingStatus =
  | 'pending'
  | 'accepted'
  | 'rejected'
  | 'confirmed'
  | 'in_progress'
  | 'completed'
  | 'cancelled'

export type BookingAction =
  | 'accept'
  | 'reject'
  | 'start'
  | 'complete'
  | 'cash-received'
  | 'confirm'
  | 'cancel'

/** Fields that are null are hidden from this person at this point. */
export interface Booking {
  id: string
  status: BookingStatus
  category: Category
  start: string
  end: string
  hours: number
  price_paisa: number
  provider_id: string
  provider_name: string
  customer_name: string
  district: District
  address: Address | null
  care_notes: string | null
  other_phone: string | null
  customer_confirmed_at: string | null
  created_at: string
  /** What the signed-in person can do now. The API decides, so no rules are repeated here. */
  actions: BookingAction[]
  /** Sewa Home's share, shown to the worker once the work is finished. */
  commission_paisa: number | null
  /** The cash still to be paid, or the payment that was made. */
  payment: Payment | null
  /** How the signed-in person can pay now. Empty if they cannot. */
  payment_methods: PaymentMethod[]
  /** An eSewa payment that the customer began, whose result is not known yet. */
  unfinished_payment: Payment | null
  review: Review | null
  can_review: boolean
}

export interface BookingDetail extends Booking {
  conversation_id: string
  /** The signed-in person's own. The other side is never told of them. */
  complaints: Complaint[]
  can_complain: boolean
  history: { status: BookingStatus; at: string; by: Role | null; reason: string }[]
}

export interface NewBooking {
  provider_id: string
  category_id: string
  address_id: string
  start: string
  hours: number
  care_notes: string
}

export const createBooking = async (booking: NewBooking) =>
  (await api.post<BookingDetail>('/bookings', booking)).data
export const listBookings = async (params: { open: boolean; limit: number; offset: number }) =>
  (await api.get<{ items: Booking[]; total: number }>('/bookings', { params })).data
export const getBooking = async (id: string) =>
  (await api.get<BookingDetail>(`/bookings/${encodeURIComponent(id)}`)).data
export const actOnBooking = async (id: string, action: BookingAction, reason = '') =>
  (await api.post<BookingDetail>(`/bookings/${id}/${action}`, { reason })).data
