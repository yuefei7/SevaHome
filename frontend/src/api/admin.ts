import type { District, Role, User } from './auth'
import { api } from './client'
import type { Payment, PaymentStatus } from './payments'
import type { VerificationStatus } from './profiles'
import type { Review } from './reviews'
import type { Category } from './services'
import type { ReviewStatus, Verification } from './verification'

export interface UserPage {
  items: User[]
  total: number
}

export const listUsers = async (params: {
  role?: Role
  verification_status?: VerificationStatus
  limit: number
  offset: number
}) =>
  (await api.get<UserPage>('/admin/users', { params })).data

export interface AdminCategory extends Category {
  is_active: boolean
  provider_count: number
}

export interface CategoryInput {
  name: string
  description: string
  is_care_service: boolean
}

export const listAllCategories = async () =>
  (await api.get<AdminCategory[]>('/admin/services')).data
export const createCategory = (data: CategoryInput) => api.post('/admin/services', data)
export const updateCategory = (
  id: string,
  changes: Partial<CategoryInput & { is_active: boolean }>,
) => api.patch(`/admin/services/${id}`, changes)
export const deleteCategory = (id: string) => api.delete(`/admin/services/${id}`)

export interface AdminVerification extends Verification {
  id: string
  provider_name: string
  district: District
  has_document: boolean
  jobs: string[]
}

export const listVerifications = async (params: {
  status: ReviewStatus
  limit: number
  offset: number
}) =>
  (await api.get<{ items: AdminVerification[]; total: number }>('/admin/verifications', { params }))
    .data
export const getDocument = async (id: string) =>
  (await api.get<Blob>(`/admin/verifications/${id}/document`, { responseType: 'blob' })).data
export const approveVerification = (id: string) => api.post(`/admin/verifications/${id}/approve`)
export const rejectVerification = (id: string, reason: string) =>
  api.post(`/admin/verifications/${id}/reject`, { reason })

export interface AdminPayment extends Payment {
  booking_id: string
  service: string
  customer_name: string
  provider_name: string
  created_at: string
}

export const listPayments = async (params: {
  status?: PaymentStatus
  limit: number
  offset: number
}) =>
  (await api.get<{ items: AdminPayment[]; total: number }>('/admin/payments', { params })).data

export interface AdminReview extends Review {
  id: string
  customer_name: string
  provider_name: string
  service: string
}

export const listAllReviews = async (params: {
  hidden?: boolean
  limit: number
  offset: number
}) => (await api.get<{ items: AdminReview[]; total: number }>('/admin/reviews', { params })).data
export const hideReview = (id: string, is_hidden: boolean) =>
  api.patch(`/admin/reviews/${id}/hide`, { is_hidden })
