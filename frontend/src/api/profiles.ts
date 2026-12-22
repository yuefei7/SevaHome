import type { District } from './auth'
import { api } from './client'

export interface CustomerProfile {
  full_name: string
  email: string
  phone: string
}

export type VerificationStatus = 'unsubmitted' | 'pending' | 'approved' | 'rejected'

export interface ProviderProfile extends CustomerProfile {
  bio: string
  years_experience: number
  district: District
  verification_status: VerificationStatus
}

export type CustomerUpdate = Partial<Omit<CustomerProfile, 'email'>>
export type ProviderUpdate = Partial<Omit<ProviderProfile, 'email' | 'verification_status'>>

export const getCustomerProfile = async () =>
  (await api.get<CustomerProfile>('/customers/me')).data
export const updateCustomerProfile = async (changes: CustomerUpdate) =>
  (await api.patch<CustomerProfile>('/customers/me', changes)).data

export const getProviderProfile = async () =>
  (await api.get<ProviderProfile>('/providers/me')).data
export const updateProviderProfile = async (changes: ProviderUpdate) =>
  (await api.patch<ProviderProfile>('/providers/me', changes)).data
