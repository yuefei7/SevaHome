import type { Role, User } from './auth'
import { api } from './client'

export interface UserPage {
  items: User[]
  total: number
}

export const listUsers = async (params: { role?: Role; limit: number; offset: number }) =>
  (await api.get<UserPage>('/admin/users', { params })).data
