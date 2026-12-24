import { api } from './client'

export type Role = 'customer' | 'provider' | 'admin'

export const DISTRICTS = ['Kathmandu', 'Lalitpur', 'Bhaktapur'] as const
export type District = (typeof DISTRICTS)[number]

export interface User {
  id: string
  email: string
  phone: string
  role: Role
  full_name: string | null
  is_active: boolean
  created_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: User
}

export interface CustomerRegistration {
  full_name: string
  email: string
  phone: string
  password: string
}

export interface ProviderRegistration extends CustomerRegistration {
  district: District
  years_experience: number
  category_ids: string[]
}

const post = async (url: string, body: object) => (await api.post<TokenResponse>(url, body)).data

export const login = (email: string, password: string) => post('/auth/login', { email, password })
export const registerCustomer = (data: CustomerRegistration) =>
  post('/auth/register/customer', data)
export const registerProvider = (data: ProviderRegistration) =>
  post('/auth/register/provider', data)
export const forgotPassword = (email: string) => api.post('/auth/forgot-password', { email })
export const resetPassword = (token: string, password: string) =>
  api.post('/auth/reset-password', { token, password })
export const logout = () => api.post('/auth/logout')
