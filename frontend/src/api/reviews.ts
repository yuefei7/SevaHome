import type { BookingDetail } from './bookings'
import { api } from './client'

/** A review as the two sides of its booking see it. */
export interface Review {
  rating: number
  comment: string
  /** An administrator has taken it off the worker's page. */
  is_hidden: boolean
  created_at: string
}

export interface PublicReview {
  id: string
  rating: number
  comment: string
  created_at: string
  first_name: string
  service: string
}

export const sendReview = async (bookingId: string, review: { rating: number; comment: string }) =>
  (await api.post<BookingDetail>(`/bookings/${bookingId}/review`, review)).data
export const listReviews = async (workerId: string, params: { limit: number; offset: number }) =>
  (
    await api.get<{ items: PublicReview[]; total: number }>(`/providers/${workerId}/reviews`, {
      params,
    })
  ).data
